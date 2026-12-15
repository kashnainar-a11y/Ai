# 🚀 CryptoTube — 100% Free Online Deployment Guide

You can deploy this dashboard online **at zero cost** using any of the following methods.

---

## ⚡ Option 1: Instant 1-Click Public Link (Fastest — 10 Seconds)

If you want an **instant, free HTTPS web link** right now (to open on your mobile phone or share with a friend without creating any accounts):

1. Make sure your server is running (`run.bat`).
2. Double-click **`share_online.bat`** in this folder.
3. It will display a public URL (e.g., `https://xxxx.a.pinggy.link`).
4. Open that link in any browser anywhere in the world!

*(Note: This link stays online as long as your computer is on and the window is open.)*

---

## 🌐 Option 2: 24/7 Permanent Cloud Hosting on Hugging Face Spaces (Easiest — No Git Required)

Hugging Face Spaces provides **100% free, 24/7 cloud hosting** (16 GB RAM, 2 vCPUs) with no credit card required.

### Steps:
1. Go to [huggingface.co](https://huggingface.co) and create a free account (or log in).
2. Click on your profile icon (top right) ➔ **"New Space"**.
3. Fill in:
   - **Space name:** `cryptotube` (or any name you like)
   - **License:** `mit` or `openrail`
   - **Space SDK:** Choose **Streamlit**
   - **Space hardware:** Choose **CPU basic (Free • 16GB RAM)**
4. Click **"Create Space"**.
5. On the next screen, click **"Files"** ➔ **"Add file"** ➔ **"Upload files"**.
6. Drag and drop these files from your local folder (`c:\Users\AnnaM\OneDrive\Documents\Ai\Crypto`):
   - `app.py`
   - `crypto_helper.py`
   - `youtube_helper.py`
   - `requirements.txt`
   - `channels.json`
7. Click **"Commit changes to main"**.
8. Hugging Face will automatically build and launch your web app in about 60 seconds.
9. Your app will be live permanently at `https://huggingface.co/spaces/YOUR_USERNAME/cryptotube`!

---

## ☁️ Option 3: Streamlit Community Cloud (100% Free Forever)

If you have a free GitHub account:

1. Upload this folder to a new repository on [github.com](https://github.com) (e.g. named `crypto-tracker`).
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **"New app"**.
4. Select your repository: `YOUR_USERNAME/crypto-tracker`.
5. Set **Main file path:** `app.py`.
6. Click **"Deploy!"**.
7. In ~1 minute, your app is online at `https://your-app-name.streamlit.app`.

---

## 🛠️ Option 4: Render.com (100% Free Web Service for HTML / Server.py)

To host the lightweight zero-compiler HTML dashboard (`index.html` + `server.py`):

1. Push your folder to a GitHub repository.
2. Sign up for free at [render.com](https://render.com).
3. Click **"New +"** ➔ **"Web Service"**.
4. Connect your GitHub repository.
5. Render will automatically detect `render.yaml` or you can enter:
   - **Environment:** `Python`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python server.py`
   - **Plan:** `Free`
6. Click **"Create Web Service"**.
7. Render gives you a free HTTPS domain: `https://cryptotube.onrender.com`.
