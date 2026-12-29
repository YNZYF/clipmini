#include <windows.h>
#include <mfapi.h>
#include <mfvirtualcamera.h>
#include <wrl/client.h>
#include <cstdio>
#include <cstdlib>
using Microsoft::WRL::ComPtr;
int wmain(){
 wchar_t flag[80]{};if(!GetEnvironmentVariableW(L"RUNNER_ENVIRONMENT",flag,80)||wcscmp(flag,L"github-hosted"))return 70;
 if(FAILED(CoInitializeEx(nullptr,COINIT_MULTITHREADED))||FAILED(MFStartup(MF_VERSION)))return 1;
 ComPtr<IMFVirtualCamera> cam;
 HRESULT hr=MFCreateVirtualCamera(MFVirtualCameraType_SoftwareCameraSource,MFVirtualCameraLifetime_Session,MFVirtualCameraAccess_CurrentUser,L"QY generated chart",L"{7B89B92E-FE71-42D0-8A41-E137D06EA184}",nullptr,0,&cam);
 if(SUCCEEDED(hr)) hr=cam->Start(nullptr);
 wprintf(L"Synthetic source HRESULT=%08X\n",(unsigned)hr);fflush(stdout);
 if(SUCCEEDED(hr)){printf("READY\n");fflush(stdout);getchar();cam->Stop();cam->Remove();}
 cam.Reset();MFShutdown();CoUninitialize();return FAILED(hr)?2:0;
}
