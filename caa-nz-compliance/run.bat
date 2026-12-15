@echo off
title CAA NZ - Compliance and Regulatory Reporting Portal
cd /d "%~dp0"
set "PY_EXE=python"
if exist "%LOCALAPPDATA%\Python\pythoncore-3.15-64\python.exe" (
  set "PY_EXE=%LOCALAPPDATA%\Python\pythoncore-3.15-64\python.exe"
) else if exist "%LOCALAPPDATA%\Python\bin\python.exe" (
  set "PY_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
)
echo Starting CAA NZ Compliance Portal on http://localhost:5050 ...
start "" http://localhost:5050
"%PY_EXE%" server.py
pause
