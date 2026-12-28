@echo off
setlocal
pushd "%~dp0"
start "" /wait "Qingyan-Preview.exe" --migration-check
set "result=%errorlevel%"
echo Migration audit exit code: %result%
if "%result%"=="3" echo Cancelled or preview already running. Close it from the tray first.
popd
pause
exit /b %result%
