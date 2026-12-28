@echo off
setlocal
pushd "%~dp0"
echo Exit Qingyan from the tray first. Testing a temporary install. No uploads.
start "" /wait "Qingyan-Preview.exe" --windows-audit
set "rc=%errorlevel%"
if "%rc%"=="0" echo PASS - local Windows installation, rollback and UI checks
if not "%rc%"=="0" echo Incomplete - check for other running instances and see the local report.
if exist "%LOCALAPPDATA%\Qingyan\Preview4-P1\Reports" start "" "%LOCALAPPDATA%\Qingyan\Preview4-P1\Reports"
popd
pause
exit /b %rc%
