# EthioRide Platform (Rider App, Driver App & Admin Console)

Built for **Addis Ababa**, **Adama**, **Bahir Dar**, and **Dire Dawa** with:
- **15% platform commission** (85% net driver payout) calculated automatically per trip.
- **Continuous GPS kilometer tracking** and fare estimation.
- **Event-driven customer notifications** when moving toward destination, reaching destination, and completing a trip.
- **Rider App, Driver App, and Admin Operations** views.

## Run Backend
```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Deploy Frontend
Host `index.html` and `manifest.json` on GitHub Pages or any static web server.
