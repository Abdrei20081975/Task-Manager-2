@echo off
cd /d "%~dp0"
py study.py --demo
if errorlevel 1 pause
