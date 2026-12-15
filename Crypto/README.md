# 🪙 CryptoTube: YouTube Crypto Intelligence Dashboard

A localhost web dashboard that monitors your favorite cryptocurrency YouTube channels, detects which coins are being discussed, and pairs the analysis with real-time market prices, 24h performance, and interactive charts.

---

## ⚡ Zero-Compiler Quick Start (Recommended)

No heavy downloads, no Visual Studio C++ build tools required!

1. Double-click [`run.bat`](file:///c:/Users/AnnaM/OneDrive/Documents/Ai/Crypto/run.bat) (or run `python server.py`).
2. Your browser will automatically open:
   ```text
   http://localhost:5000
   ```

---

## 🌟 Key Features

- **No Visual C++ Build Tools Needed**: Built using Python's standard web server and standard libraries (`requests`), running smoothly on all Python versions (3.10, 3.11, 3.12, 3.13+).
- **Zero API Key Requirement**: Automatically parses public YouTube feeds and handles.
- **Real-Time Crypto Market Data**: Live prices, 24h changes, market cap, and volume from public endpoints.
- **Crypto Mention Detection**: Intelligent entity extraction and ticker matching (`BTC`, `ETH`, `SOL`, `XRP`, `ADA`, `DOGE`, `SUI`, etc.).
- **Interactive Localhost Dashboard**:
  - **📊 Leaderboard & Mentions**: Most discussed coins, mention counts, and 24h market table.
  - **📺 Video Feed**: Thumbnail previews, direct YouTube watch links, and highlighted crypto badges.
  - **🔍 Coin Deep Dive**: 7-day price charts and all channel videos mentioning that coin.
  - **⚙️ Manage Channels**: Add and remove channels directly in the UI.

---

## 📁 Files

- [`server.py`](file:///c:/Users/AnnaM/OneDrive/Documents/Ai/Crypto/server.py): Zero-compiler local web server.
- [`index.html`](file:///c:/Users/AnnaM/OneDrive/Documents/Ai/Crypto/index.html): Dark-mode web interface with interactive charts.
- [`crypto_helper.py`](file:///c:/Users/AnnaM/OneDrive/Documents/Ai/Crypto/crypto_helper.py): Crypto entity database, text scanner, and live price fetcher.
- [`youtube_helper.py`](file:///c:/Users/AnnaM/OneDrive/Documents/Ai/Crypto/youtube_helper.py): YouTube handle resolver and RSS video parser.
- [`run.bat`](file:///c:/Users/AnnaM/OneDrive/Documents/Ai/Crypto/run.bat): 1-click launcher for Windows.
