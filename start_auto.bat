@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo  RemoteLab - Auto (restarts tunnel until up)
echo ============================================

cd /d "%~dp0\server"

rem --- Python check ---
where python >nul 2>nul
if errorlevel 1 (
    echo [X] Python not found.
    pause
    exit /b 1
)

rem --- Start server if not running ---
echo [i] Checking server on port 8080...
netstat -an | findstr ":8080" | findstr "LISTENING" >nul
if errorlevel 1 (
    echo [i] Server not running, starting...
    start "RemoteLab Server" python api_server.py
) else (
    echo [i] Server already running.
)

rem --- Start tunnel with retries ---
echo [i] Starting cloudflared (will retry until URL appears)...
:loop
if exist cloudflared.exe (
    echo [i] Attempting tunnel...
    for /f "delims=" %%i in ('cloudflared tunnel --url http://127.0.0.1:8080 2>&1') do (
        echo %%i
        echo %%i | findstr "trycloudflare.com" >nul
        if not errorlevel 1 (
            echo.
            echo ============================================
            echo  URL FOUND: %%i
            echo  Send this URL to the agent!
            echo ============================================
        )
    )
) else (
    echo [X] cloudflared.exe not found. Download it into the server folder.
    pause
    exit /b 1
)
echo.
echo [i] Tunnel dropped. Restarting in 10s...
timeout /t 10 /nobreak >nul
goto loop
