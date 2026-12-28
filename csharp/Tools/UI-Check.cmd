@echo off
setlocal
pushd "%~dp0"
start "" /wait "Qingyan-Preview.exe" --ui-check
set "result=%errorlevel%"
echo UI test exit code: %result%
if "%result%"=="0" echo PASS - opening generated demo images.
if "%result%"=="0" start "" "%LOCALAPPDATA%\Qingyan\Preview4-P1\Diagnostics"
if "%result%"=="3" echo Exit the preview from its tray icon first.
if "%result%"=="2" echo See %%LOCALAPPDATA%%\Qingyan\Preview4-P1\UI-check.log
popd
pause
exit /b %result%
