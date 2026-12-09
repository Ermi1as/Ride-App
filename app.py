"""Awash Ride API: lightweight FastAPI backend for Adama landmarks, fare calculation, and wallet top-ups.

Run locally: uvicorn app:app --host 0.0.0.0 --port 7860
"""
import math
import time
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Awash Ride API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

ADAMA_LANDMARKS = [
    {"id": "bole", "name": "Adama, Bole", "area": "Bole Sub-city", "lat": 8.5414, "lng": 39.2689},
    {"id": "fedhasa", "name": "Fedhasa Photography Studio", "area": "Bole Sub-city, Adama", "lat": 8.5432, "lng": 39.2705},
    {"id": "astu", "name": "ASTU Main Gate", "area": "Adama Science & Technology Univ.", "lat": 8.5636, "lng": 39.2896},
    {"id": "wako_gutu", "name": "Wako Gutu Square", "area": "City Center, Adama", "lat": 8.5469, "lng": 39.2671},
    {"id": "hospital", "name": "Adama General Hospital", "area": "Hospital Road, Adama", "lat": 8.5368, "lng": 39.2662},
    {"id": "wangari", "name": "Wangari Hotel & Restaurant", "area": "Franko, Adama", "lat": 8.5450, "lng": 39.2730},
    {"id": "gadaa", "name": "Gadaa Resort", "area": "Sodere Road, Adama", "lat": 8.5315, "lng": 39.2640},
]

SUPPORTED_PROVIDERS = {
    "cbebirr": "CBEBirr",
    "ebirr_kaafi": "EBIRR-Kaafi",
    "ebirr_nib": "EBIRR-NIB",
    "corporate": "Corporate",
    "telebirr": "Telebirr",
    "ebirr_coopay": "EBIRR-Coopay",
    "cash": "Cash",
    "ebirr_wegagen": "Ebirr-Wegagen",
}


class TopUpRequest(BaseModel):
    phone: str
    provider_id: str
    amount: float


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


@app.get("/")
async def root():
    return {
        "ok": True,
        "service": "Awash Ride API",
        "city": "Adama, Ethiopia",
        "endpoints": ["/api/places", "/api/estimate", "/api/topup"],
    }


@app.get("/api/places")
async def search_places(q: Optional[str] = Query(default="")):
    query = (q or "").strip().lower()
    if not query:
        return ADAMA_LANDMARKS
    return [
        p for p in ADAMA_LANDMARKS
        if query in p["name"].lower() or query in p["area"].lower()
    ]


@app.get("/api/estimate")
async def estimate_fare(origin_id: str = "bole", dest_id: str = "fedhasa"):
    origin = next((p for p in ADAMA_LANDMARKS if p["id"] == origin_id), ADAMA_LANDMARKS[0])
    dest = next((p for p in ADAMA_LANDMARKS if p["id"] == dest_id), None)
    if not dest:
        raise HTTPException(status_code=404, detail="Destination not found")
    dist_km = max(0.8, round(_haversine_km(origin["lat"], origin["lng"], dest["lat"], dest["lng"]), 2))
    base_fare = 65.0
    per_km = 28.0
    gross_fare = round(base_fare + dist_km * per_km, 2)
    cashback = round(gross_fare * 0.05, 2)
    eta_mins = max(1, int(round(dist_km * 2.5)))
    return {
        "origin": origin["name"],
        "destination": dest["name"],
        "distance_km": dist_km,
        "eta_minutes": eta_mins,
        "currency": "ETB",
        "fare": gross_fare,
        "cashback_5pct": cashback,
    }


@app.post("/api/topup")
async def create_topup(payload: TopUpRequest):
    if payload.provider_id not in SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported payment provider")
    if payload.amount < 10:
        raise HTTPException(status_code=400, detail="Minimum top-up is ETB 10")
    return {
        "ok": True,
        "reference": f"AWR-{int(time.time())}",
        "provider": SUPPORTED_PROVIDERS[payload.provider_id],
        "phone": payload.phone,
        "amount": round(payload.amount, 2),
        "currency": "ETB",
        "status": "CREDITED",
    }
