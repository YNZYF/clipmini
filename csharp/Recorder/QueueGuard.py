"""Serialize queue head/size snapshots with reset and device reconnection on resume."""
from pathlib import Path
import sys
src=Path(sys.argv[1])/"ScreenRecorderLibNative"
def update(file,old,new):
    p=src/file
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=1:raise RuntimeError(f"Unexpected pinned source in {file}")
    p.write_text(s.replace(old,new),encoding="utf-8")
update("WASAPICapture.h",
       "INT64 QyFirstStamp() const {return m_RecordedAudioPackets.empty()?0:m_RecordedAudioPackets.front().timestamp100ns;}",
       "INT64 QyFirstStamp() const;")
update("WASAPICapture.cpp",
       "UINT64 WASAPICapture::GetNextFrameCount()\n{",
       """INT64 WASAPICapture::QyFirstStamp() const
{
    const std::lock_guard<std::mutex> captureLock(m_TaskWrapperImpl->m_Mutex);
    return m_RecordedAudioPackets.empty()?0:m_RecordedAudioPackets.front().timestamp100ns;
}
UINT64 WASAPICapture::GetNextFrameCount()
{
    const std::lock_guard<std::mutex> captureLock(m_TaskWrapperImpl->m_Mutex);""")
update("AudioManager.cpp",
       "void AudioManager::ClearRecordedBytes()\n{",
       """void AudioManager::ClearRecordedBytes()
{
    // The sample collector takes this same lock before inspecting all devices.
    EnterCriticalSection(&m_CriticalSection);
    LeaveCriticalSectionOnExit leaveOnExit(&m_CriticalSection);""")
