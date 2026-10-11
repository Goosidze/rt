@echo off
cd /d "%~dp0"
if not exist "C:\RemoteLab_work" mkdir "C:\RemoteLab_work"
echo Starting RemoteLab watcher (one window). Do not run this twice.
python "%~dp0watcher.py"
pause
