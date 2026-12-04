@echo off
title Start a Shorts Test
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" if exist "%USERPROFILE%\Jarvis\.venv\Scripts\python.exe" cd /d "%USERPROFILE%\Jarvis"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo Jarvis isn't installed on this PC yet. Double-click "Install Jarvis" first.
  pause
  exit /b 1
)
echo Shorts tests: one at a time, 6 Shorts each side. Uses no Claude. Nothing changes by itself.
echo.
".venv\Scripts\python.exe" -m studio experiment status
echo.
echo   1  Very short Shorts (about 20 s) vs normal
echo   2  Music vs no music
echo   3  Bright vs dark first frame
echo   4  Stop the running test
echo   5  Just look, change nothing
echo.
choice /c 12345 /n /m "Pick 1-5: "
if errorlevel 5 goto done
if errorlevel 4 ".venv\Scripts\python.exe" -m studio experiment stop & goto done
if errorlevel 3 ".venv\Scripts\python.exe" -m studio experiment start first_frame & goto done
if errorlevel 2 ".venv\Scripts\python.exe" -m studio experiment start music & goto done
if errorlevel 1 ".venv\Scripts\python.exe" -m studio experiment start very_short & goto done
:done
echo.
pause
