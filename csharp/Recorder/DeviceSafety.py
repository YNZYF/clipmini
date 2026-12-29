# Defensive handling of ordinary device removal/service shutdown in pinned audio SDK.
from pathlib import Path
import sys
root=Path(sys.argv[1])/"ScreenRecorderLibNative"
def swap(name,pairs):
 p=root/name
 s=p.read_text(encoding="utf-8")
 for old,new,num in pairs:
  if s.count(old)!=num: raise RuntimeError(f"Unexpected {name} layout: {old[:60]}")
  s=s.replace(old,new)
 p.write_text(s,encoding="utf-8")
old="""IMMDevice *pMMDevice;
	GetAudioDevice(pwstrDeviceId, &pMMDevice);
	GetAudioDeviceFriendlyName(pMMDevice, &deviceName);
	GetAudioDeviceFlow(pMMDevice, &flow);"""
new="""if (!pwstrDeviceId || !m_CaptureClient) return S_OK;
    CComPtr<IMMDevice> pMMDevice;
    if (FAILED(GetAudioDevice(pwstrDeviceId, &pMMDevice)) || !pMMDevice || FAILED(GetAudioDeviceFlow(pMMDevice,&flow))) {
        if(m_CaptureClient->GetDeviceName()==pwstrDeviceId) m_CaptureClient->SetOffline(true);
        return S_OK;
    }
    GetAudioDeviceFriendlyName(pMMDevice,&deviceName);"""
swap("WASAPINotify.cpp",[(old,new,3),("m_CaptureClient->SetDefaultDevice(flow, role, pwstrDeviceId);","m_CaptureClient->SetDefaultDevice(flow, role, pwstrDeviceId);\n        if(!pwstrDeviceId)return S_OK;",1),('LOG_DEBUG(L"Added audio device %s", deviceName);','LOG_DEBUG(L"Added audio device %s", deviceName.c_str());',1),('LOG_DEBUG(L"Removed audio device %s", deviceName);','LOG_DEBUG(L"Removed audio device %s", deviceName.c_str());',1)])
swap("CoreAudio.util.cpp",[("HRESULT GetAudioDevice(_In_ LPCWSTR pwstrId, _Outptr_ IMMDevice **ppMMDevice) {","HRESULT GetAudioDevice(_In_ LPCWSTR pwstrId, _Outptr_ IMMDevice **ppMMDevice) {\n if(!ppMMDevice)return E_POINTER; *ppMMDevice=nullptr; if(!pwstrId)return E_INVALIDARG;",1),("*ppMMDevice = pDevice;\n\t(*ppMMDevice)->AddRef();","if(!pDevice)return E_NOTFOUND;\n\t*ppMMDevice = pDevice;\n\t(*ppMMDevice)->AddRef();",1),("HRESULT GetAudioDeviceFlow(_In_ IMMDevice *pMMDevice, _Out_ EDataFlow *pFlow)\n{","HRESULT GetAudioDeviceFlow(_In_ IMMDevice *pMMDevice, _Out_ EDataFlow *pFlow)\n{\n if(!pMMDevice||!pFlow)return E_POINTER;",1),("HRESULT GetAudioDeviceFriendlyName(_In_ IMMDevice *pDevice, _Out_ std::wstring *deviceName) {","HRESULT GetAudioDeviceFriendlyName(_In_ IMMDevice *pDevice, _Out_ std::wstring *deviceName) {\n if(!pDevice||!deviceName)return E_POINTER;",1)])
swap("WASAPICapture.cpp",[("LPWSTR deviceId;\n\t\t\tpDevice->GetId(&deviceId);","LPWSTR deviceId=nullptr;\n            hr=pDevice->GetId(&deviceId); if(FAILED(hr)||!deviceId)return FAILED(hr)?hr:E_NOTFOUND;",1)])
