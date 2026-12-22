@echo off
setlocal
python "%~dp0launch.py" render
if errorlevel 1 pause
