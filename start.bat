@echo off
cd /d "%~dp0"
py study.py
if errorlevel 1 pause
