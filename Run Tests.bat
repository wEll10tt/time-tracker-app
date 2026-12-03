@echo off
rem Runs the automated regression tests. They use a temporary database
rem and never touch data\timetracker.db.
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -m unittest discover -s tests -v
    goto done
)

for %%D in ("%USERPROFILE%\anaconda3" "%LOCALAPPDATA%\anaconda3" "%ProgramData%\anaconda3" "%USERPROFILE%\miniconda3" "%LOCALAPPDATA%\miniconda3" "%ProgramData%\miniconda3") do (
    if exist "%%~D\python.exe" (
        set "PATH=%%~D;%%~D\Library\mingw-w64\bin;%%~D\Library\usr\bin;%%~D\Library\bin;%%~D\Scripts;%PATH%"
        "%%~D\python.exe" -m unittest discover -s tests -v
        goto done
    )
)

where python >nul 2>nul
if %errorlevel%==0 (
    python -m unittest discover -s tests -v
    goto done
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -m unittest discover -s tests -v
    goto done
)

echo Could not find Python 3. See README.md, "Installation".

:done
echo.
pause
