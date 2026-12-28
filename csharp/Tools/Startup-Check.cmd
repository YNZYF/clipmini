@echo off
setlocal
pushd "%~dp0"
start "" /wait "Qingyan-Preview.exe" --preview-health
set "result=%errorlevel%"
if "%result%"=="0" echo PASS - Application, desktop window and current user storage checks passed.
if "%result%"=="2" echo Check failed. Keep your current installation and all copies of the profile.
if "%result%"=="3" echo Close the preview from its tray icon before trying again.
popd
pause
exit /b %result%
