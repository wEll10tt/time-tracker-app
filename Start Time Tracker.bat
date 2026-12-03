@echo off
rem Starts the Time Tracker. Looks for Python in this order:
rem   1) a virtual environment in this folder (.venv)
rem   2) Anaconda / Miniconda in a standard install location
rem   3) pythonw on PATH, then the Windows "py" launcher (pyw)
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0TimeTracker.pyw"
    exit /b
)

for %%D in ("%USERPROFILE%\anaconda3" "%LOCALAPPDATA%\anaconda3" "%ProgramData%\anaconda3" "%USERPROFILE%\miniconda3" "%LOCALAPPDATA%\miniconda3" "%ProgramData%\miniconda3") do (
    if exist "%%~D\pythonw.exe" (
        rem Conda needs these folders on PATH so the window toolkit can load
        set "PATH=%%~D;%%~D\Library\mingw-w64\bin;%%~D\Library\usr\bin;%%~D\Library\bin;%%~D\Scripts;%PATH%"
        start "" "%%~D\pythonw.exe" "%~dp0TimeTracker.pyw"
        exit /b
    )
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0TimeTracker.pyw"
    exit /b
)

where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 "%~dp0TimeTracker.pyw"
    exit /b
)

echo Could not find Python 3.
echo Install Python from https://www.python.org/downloads/ (tick "Add python.exe to PATH")
echo or Anaconda from https://www.anaconda.com/download, then try again.
pause
