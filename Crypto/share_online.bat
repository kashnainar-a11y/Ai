@echo off
title CryptoTube Online Sharing Tunnel
echo ========================================================
echo   CryptoTube - Instant Free Public Online Link
echo ========================================================
echo Creating secure free public HTTPS URL for your dashboard...
echo Keep this window open while you want the link to stay active.
echo.
ssh -p 443 -R0:localhost:5000 -o StrictHostKeyChecking=no a.pinggy.io
pause
