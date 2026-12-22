@echo off
rem ---------------------------------------------------------------------------
rem Build the Windows installer: dist\LocalWrite-Setup.exe
rem
rem 1. Builds a fresh dist\LocalWrite\LocalWrite.exe (build_exe.bat).
rem 2. Packs it with Inno Setup 6 (installer\localwrite.iss).
rem
rem Needs Inno Setup 6: https://jrsoftware.org/isdl.php
rem   or: winget install JRSoftware.InnoSetup
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"

call "%~dp0build_exe.bat" || exit /b 1

set "ISCC="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC (where iscc >nul 2>&1 && set "ISCC=iscc")
if not defined ISCC (
    echo Inno Setup 6 was not found. Install it with:  winget install JRSoftware.InnoSetup
    exit /b 1
)

for /f "usebackq delims=" %%v in (`call "%~dp0.venv\Scripts\python.exe" -c "import localwrite; print(localwrite.__version__)"`) do set "APPVER=%%v"
if not defined APPVER ( echo Could not read the LocalWrite version. & exit /b 1 )

echo.
echo [6/6] Building the installer for LocalWrite %APPVER%...
"%ISCC%" /Q /DAppVersion=%APPVER% installer\localwrite.iss || exit /b 1

if not exist "dist\LocalWrite-Setup.exe" ( echo Installer build failed. & exit /b 1 )
echo.
echo Built: %~dp0dist\LocalWrite-Setup.exe
echo Note: the installer is unsigned; Windows may show a security warning the first time it runs.
