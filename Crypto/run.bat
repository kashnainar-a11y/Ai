@echo off
echo ========================================================
echo   Launching CryptoTube - YouTube Crypto Tracker (Localhost)
echo ========================================================
echo.

echo [1/2] Installing lightweight requests library (zero C++ compiler needed)...
python -m pip install requests
if %errorlevel% neq 0 (
    echo [!] Failed to install requests. Make sure Python is added to PATH.
    pause
    exit /b %errorlevel%
)

echo.
echo [2/2] Starting CryptoTube local server on http://localhost:5000 ...
python server.py
pause
