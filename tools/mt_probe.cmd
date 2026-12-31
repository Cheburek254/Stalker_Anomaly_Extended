@echo off
setlocal
if not defined LZ_VCVARS exit /b 1
call "%LZ_VCVARS%" x64 >nul
if errorlevel 1 exit /b 2
cl.exe /nologo /EHsc /std:c++17 /O2 /W3 /I. "%~dp0mt_probe.cpp" /Fe:mt_probe.exe
if errorlevel 1 exit /b 3
exit /b 0
