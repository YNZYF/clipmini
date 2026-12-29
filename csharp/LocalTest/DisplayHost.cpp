#define UNICODE
#include <windows.h>
#include <setupapi.h>
#include <newdev.h>
#include <cstdio>
#include <vector>
#include <string>
#include <set>
#pragma comment(lib,"setupapi.lib")
#pragma comment(lib,"newdev.lib")
struct ScaleGet {DISPLAYCONFIG_DEVICE_INFO_HEADER header; INT32 minimum,current,maximum;};
struct ScaleSet {DISPLAYCONFIG_DEVICE_INFO_HEADER header; INT32 current;};
std::vector<DISPLAYCONFIG_PATH_INFO> Paths(){
 UINT32 n=0,m=0;if(GetDisplayConfigBufferSizes(QDC_ONLY_ACTIVE_PATHS,&n,&m)!=ERROR_SUCCESS)return {};
 std::vector<DISPLAYCONFIG_PATH_INFO> ps(n);std::vector<DISPLAYCONFIG_MODE_INFO> ms(m);
 if(QueryDisplayConfig(QDC_ONLY_ACTIVE_PATHS,&n,ps.data(),&m,ms.data(),nullptr)!=ERROR_SUCCESS)return {};
 ps.resize(n);return ps;
}
std::wstring Source(const DISPLAYCONFIG_PATH_INFO& p){
 DISPLAYCONFIG_SOURCE_DEVICE_NAME name{};name.header={DISPLAYCONFIG_DEVICE_INFO_GET_SOURCE_NAME,sizeof(name),p.sourceInfo.adapterId,p.sourceInfo.id};
 return DisplayConfigGetDeviceInfo(&name.header)==ERROR_SUCCESS?name.viewGdiDeviceName:L"";
}
int wmain(int argc,wchar_t**argv){
 wchar_t host[64]{};GetEnvironmentVariableW(L"RUNNER_ENVIRONMENT",host,64);if(wcscmp(host,L"github-hosted")||argc!=2)return 2;
 std::set<std::wstring> orig;for(auto p:Paths())orig.insert(Source(p));
 GUID cls{};wchar_t clsname[128]{};if(!SetupDiGetINFClassW(argv[1],&cls,clsname,128,nullptr)||_wcsicmp(clsname,L"Display"))return 3;
 HDEVINFO list=SetupDiCreateDeviceInfoList(&cls,nullptr);if(list==INVALID_HANDLE_VALUE)return 4;
 SP_DEVINFO_DATA dev{};dev.cbSize=sizeof(dev);const wchar_t id[]=L"Root\\MttVDD\0";
 bool ok=SetupDiCreateDeviceInfoW(list,clsname,&cls,L"QY isolated synthetic display",nullptr,DICD_GENERATE_ID,&dev)
  && SetupDiSetDeviceRegistryPropertyW(list,&dev,SPDRP_HARDWAREID,(BYTE*)id,sizeof(id)) && SetupDiCallClassInstaller(DIF_REGISTERDEVICE,list,&dev);
 DWORD e=ok?ERROR_SUCCESS:GetLastError();SetupDiDestroyDeviceInfoList(list);
 if(!ok){printf("Windows refused to create test monitor (%lu)\n",e);return 5;}
 BOOL reboot=FALSE;if(!UpdateDriverForPlugAndPlayDevicesW(nullptr,id,argv[1],0,&reboot)||reboot){
  printf("Driver installation unavailable on this hosted OS, error=%lu reboot=%d\n",GetLastError(),reboot);return 6;}
 for(int i=0;i<18;i++){Sleep(1000);SetDisplayConfig(0,nullptr,0,nullptr,SDC_APPLY|SDC_TOPOLOGY_EXTEND);if(Paths().size()>=2)break;}
 auto now=Paths();int scales=0;std::set<std::wstring> attached;
 for(auto p:now){auto name=Source(p);if(name.empty())continue;attached.insert(name);if(orig.count(name))continue;
  ScaleGet q{};q.header={static_cast<DISPLAYCONFIG_DEVICE_INFO_TYPE>(-3),sizeof(q),p.sourceInfo.adapterId,p.sourceInfo.id};
  if(DisplayConfigGetDeviceInfo(&q.header)!=ERROR_SUCCESS)continue;
  int target=(q.current<q.maximum)?q.current+1:((q.current>q.minimum)?q.current-1:q.current);
  if(target==q.current)continue;
  ScaleSet set{};set.header={static_cast<DISPLAYCONFIG_DEVICE_INFO_TYPE>(-4),sizeof(set),p.sourceInfo.adapterId,p.sourceInfo.id};set.current=target;
  if(DisplayConfigSetDeviceInfo(&set.header)==ERROR_SUCCESS){scales++;break;}
 }
 printf("Synthetic layout: before=%zu after=%zu scale changes on new displays=%d\n",orig.size(),attached.size(),scales);
 return attached.size()>=2?0:7;
}
