@echo off
setlocal
cd /d "%~dp0.."
if not exist build\tests mkdir build\tests
rem Uses an existing Microsoft C++ Build Tools installation; installs nothing.
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" exit /b 2
for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "TASK_VS=%%i"
if not defined TASK_VS exit /b 2
call "%TASK_VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 2
set "TASK_FAILED="
for %%t in (local_sensor_test device_logic_test) do call :run %%t
if defined TASK_FAILED exit /b 1
exit /b 0

:run
cl /nologo /EHsc /W4 /Fe:build\tests\%1.exe /Fo:build\tests\%1.obj tests\%1.cpp
if errorlevel 1 goto failed
build\tests\%1.exe
if %errorlevel%==0 exit /b 0
:failed
echo FAILED: %1
set "TASK_FAILED=1"
exit /b 1
