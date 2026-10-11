@echo off
rem ============================================
rem  RemoteLab - MANUAL start (debug mode)
rem  This window will NOT close automatically.
rem  Run this, see the error, copy the text.
rem ============================================
cd /d "%~dp0\server"
echo cwd: %CD%
where python
python --version
echo.
echo Starting server...
python api_server.py
echo.
echo Server exited. Window stays open - copy the text above.
pause
