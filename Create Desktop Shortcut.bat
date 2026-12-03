@echo off
rem Puts a "Time Tracker" shortcut on your desktop. Run once.
set "TARGET=%~dp0Start Time Tracker.bat"
powershell -NoProfile -Command ^
  "$d=[Environment]::GetFolderPath('Desktop');" ^
  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Time Tracker.lnk'));" ^
  "$s.TargetPath='%TARGET%'; $s.WorkingDirectory='%~dp0'; $s.WindowStyle=7;" ^
  "$s.IconLocation='%SystemRoot%\System32\shell32.dll,250'; $s.Save()"
echo Shortcut created on your desktop.
pause
