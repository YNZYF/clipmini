# Build-only, reviewed substitutions against the pinned ScreenRecorderLib revision.
from pathlib import Path
import sys
root=Path(sys.argv[1])/"ScreenRecorderLibNative"
def edit(name,pairs):
    path=root/name
    data=path.read_text(encoding="utf-8")
    for old,new in pairs:
        if data.count(old)!=1: raise RuntimeError(f"unexpected source layout in {name}: {old[:72]!r}")
        data=data.replace(old,new,1)
    path.write_text(data,encoding="utf-8")
edit("AudioManager.h",[("FRAME_AUDIO_DATA *GrabAudioSamples();","FRAME_AUDIO_DATA *GrabAudioSamples(INT64 upto=-1);"),("private:","private:\n INT64 m_QyClockOrigin100=0;")])
edit("AudioManager.cpp",[("AudioManager::GrabAudioSamples()","AudioManager::GrabAudioSamples(INT64 upto)")])
edit("WASAPICapture.h",[("UINT64 GetNextFrameCount();","INT64 QyFirstStamp() const {return m_RecordedAudioPackets.empty()?0:m_RecordedAudioPackets.front().timestamp100ns;}\n UINT64 GetNextFrameCount();")])
edit("WASAPICapture.cpp",[("UINT64 a, AudioPacket b","UINT64 a, const AudioPacket &b"),("recordedPacket.frameCount -= packetFrameCountToCopy;","recordedPacket.frameCount -= packetFrameCountToCopy;\n                recordedPacket.timestamp100ns += (static_cast<INT64>(packetFrameCountToCopy)*10000000LL + m_InputFormat.sampleRate/2)/m_InputFormat.sampleRate;"),("memset(pData, 0, sizeof(pData));","/* Silent packet: no access to the WASAPI-owned buffer. */"),("memcpy_s(bufferData.get(), bufferByteCount, pData, size);","if (!nBlockAlign || nNumFramesToRead > static_cast<UINT32>(bufferByteCount) / nBlockAlign) { pAudioCaptureClient->ReleaseBuffer(nNumFramesToRead); return E_UNEXPECTED; } if ((dwFlags & AUDCLNT_BUFFERFLAGS_SILENT)!=0) memset(bufferData.get(),0,size); else if (pData) memcpy_s(bufferData.get(),bufferByteCount,pData,size); else { pAudioCaptureClient->ReleaseBuffer(nNumFramesToRead); return E_POINTER; }")])
edit("TimelineManager.cpp",[("""INT64 audioDriftCorrection = m_AudioCorrector->GetDriftCorrection(
GetRenderedVideoFrameCount(),
GetNextAudioFrameStartPosition(),
GetNextVideoFrameStartPosition());""","const INT64 audioDriftCorrection=0; // exact PCM frame counts and per-packet QPC already discipline audio time")])
edit("OutputManager.h",[("HRESULT RenderFrame(_In_ const FrameWriteModel &model);","HRESULT RenderFrame(_In_ const FrameWriteModel &model);\n HRESULT QyWriteAudioTail(std::vector<BYTE> &data);")])
edit("OutputManager.cpp",[("HRESULT OutputManager::RenderFrame(_In_ const FrameWriteModel &model) {", """HRESULT OutputManager::QyWriteAudioTail(std::vector<BYTE> &data){
 if(data.empty()||!m_SinkWriter)return S_OK;
 EnterCriticalSection(&m_CriticalSection); LeaveCriticalSectionOnExit leave(&m_CriticalSection);
 const auto n=data.size()/(2*m_AudioOptions->GetAudioChannels());
 const auto duration=m_TimelineManager->OnAudioPacket(static_cast<int>(n),m_AudioOptions->GetAudioSamplesPerSecond());
 return WriteAudioSamplesToVideo(m_TimelineManager->GetCurrentAudioFrameStartPosition(),duration,m_AudioStreamIndex,data.data(),static_cast<DWORD>(data.size()));
}
HRESULT OutputManager::RenderFrame(_In_ const FrameWriteModel &model) {""")])
edit("RecordingManager.cpp",[
 ("cancellation_token token = m_TaskWrapperImpl->m_RecordTaskCts.get_token();", """INT64 qyLastWrittenVideo=0;
 auto qyTail=[&]()->HRESULT{
  if(!GetAudioOptions()->IsAudioEnabled() || !qyLastWrittenVideo || recorderMode!=RecorderModeInternal::Video)return S_OK;
  std::unique_ptr<FRAME_AUDIO_DATA> tail(m_AudioManager->GrabAudioSamples(qyLastWrittenVideo));
  return tail?m_OutputManager->QyWriteAudioTail(tail->Data):S_OK;
 };
 cancellation_token token = m_TaskWrapperImpl->m_RecordTaskCts.get_token();"""),
 ("if (GetAudioOptions()->IsAudioEnabled()) {\n\t\t\taudioPacket.reset", "if (GetAudioOptions()->IsAudioEnabled() && !m_IsPaused) {\n\t\t\taudioPacket.reset"),
 ("if (RecordingNewAudioCallback != nullptr && !m_IsDestructing) {","if (audioPacket->Info && RecordingNewAudioCallback != nullptr && !m_IsDestructing) {"),
 ("if (m_IsPaused) {\n\t\t\tif (m_TimelineManager->isMediaClockRunning())", "if (m_IsPaused) {\n            RETURN_RESULT_ON_BAD_HR(hr=qyTail(),L\"Failed to flush audio at pause\");\n\t\t\tif (m_TimelineManager->isMediaClockRunning())"),
 ("if (GetAudioOptions()->IsAudioEnabled()) {\n\t\t\tconst INT64 nextAudioPacketStartPos100Nanos", "if (GetAudioOptions()->IsAudioEnabled() && audioPacket && !token.is_canceled()) {\n\t\t\tconst INT64 nextAudioPacketStartPos100Nanos"),
 ('L"Failed to render frame");\n\t\t\tif (recorderMode', 'L"Failed to render frame");\n            qyLastWrittenVideo=m_TimelineManager->GetNextVideoFrameStartPosition();\n\t\t\tif (recorderMode'),
 ("\n\tif (m_AudioManager) {\n\t\tm_AudioManager->StopCapture();\n\t}\n\treturn CAPTURE_RESULT(hr);","\n    if(SUCCEEDED(hr))hr=qyTail();\n\tif (m_AudioManager) {\n\t\tm_AudioManager->StopCapture();\n\t}\n\treturn CAPTURE_RESULT(hr);")
])
edit("TimelineManager.cpp", [("INT64 timeRemaining100Nanos = max(0ll, m_TargetVideoFrameDuration100Nanos - GetTimeSinceLastFrame100Nanos());", """INT64 timeRemaining100Nanos = max(0ll, m_TargetVideoFrameDuration100Nanos - GetTimeSinceLastFrame100Nanos());
 if(isMediaClockRunning()){
  INT64 now=0;
  if(SUCCEEDED(GetMediaTimeStamp(&now))){
   const INT64 target=static_cast<INT64>((static_cast<double>(m_RenderedVideoFrameCount)+1.0)*m_TargetVideoFrameDurationMillis*10000.0+0.5);
   timeRemaining100Nanos=(std::min)(timeRemaining100Nanos,(std::max)(0LL,target-now));
  }
 }""")])
