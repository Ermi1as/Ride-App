---
title: Awash Ride
emoji: 🚖
colorFrom: green
colorTo: emerald
sdk: docker
app_port: 7860
---

# Awash Ride — Adama City Mobility & Ride Hailing

A mobile-first Progressive Web App (PWA) for ride-hailing, destination search, and digital wallet top-ups in Adama, Ethiopia, packaged with an optional FastAPI backend.

## Included Files
- `index.html` — Complete single-file PWA frontend (Map Home, Navigation Drawer, `+251` Sign-In & OTP sheet, Adama Destination Search, Profile & Settings, Wallet & Top-Up).
- `manifest.json` — Web App Manifest configured with relative `./` paths for GitHub Pages.
- `sw.js` — Offline-first Service Worker for instant caching.
- `app.py` — Optional FastAPI backend API for Adama landmarks, fare calculation, and top-up verification.
- `requirements.txt` & `Dockerfile` — Container deployment files for Hugging Face Spaces or any Docker host.
- `changelog.json` — Release history.

## Deploy Frontend on GitHub Pages
1. Upload `index.html`, `manifest.json`, and `sw.js` to the root of your GitHub repository.
2. Open **Settings → Pages**, select the `main` branch (`/ (root)`), and click **Save**.
3. Open `https://<your-username>.github.io/<repo-name>/` on mobile or desktop.

## Run Optional Backend Locally or on Docker
```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 7860
```
