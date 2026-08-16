@echo off
cd /d "%~dp0"
"C:\Users\lam wan\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" run_weekly.py >> "%~dp0task.log" 2>&1
