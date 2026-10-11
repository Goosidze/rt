@echo off
setlocal
cd /d "%~dp0"
echo === RemoteLab start %date% %time% === > start.log
echo [1] where python >> start.log 2>&1
where python >> start.log 2>&1
echo [2] python version >> start.log 2>&1
python --version >> start.log 2>&1
echo [3] cd server >> start.log 2>&1
cd /d "%~dp0\server" >> start.log 2>&1
echo     cwd: %CD% >> start.log
echo [4] check cloudflared >> start.log 2>&1
if not exist cloudflared.exe (
    echo     downloading... >> start.log
    curl -sL --max-time 180 -o cloudflared.exe https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe >> start.log 2>&1
)
echo [5] launch python >> start.log 2>&1
python api_server.py >> ..\start.log 2>&1
echo [6] exit code %errorlevel% >> ..\start.log
echo.
echo ============================================
echo  Server stopped. Details in start.log
echo  (open RemoteLab folder - start.log)
echo ============================================
pause
