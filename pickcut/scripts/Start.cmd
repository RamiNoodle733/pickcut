@echo off
setlocal
python "%~dp0launch.py" board
if errorlevel 1 pause
