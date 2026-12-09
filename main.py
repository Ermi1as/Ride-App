"""EthioRide Platform Backend (FastAPI).

Covers:
- Multi-city support across Ethiopia (Addis Ababa, Adama, Bahir Dar, Dire Dawa)
- Haversine + road-factor distance & fare calculation engine with 15% platform commission
- Real-time driver & rider WebSocket/REST telemetry + spatial matching
- Event-driven trip lifecycle notifications (En Route / Starting, Arrived / Reached Destination, Completed)
- Admin fleet, commission, and dispute operations endpoints

Run: uvicorn main:app --host 0.0.0.0 --port 8000
"""
import math
import time
import uuid
from typing import Dict, List, Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="EthioRide Multi-City Mobility API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

COMMISSION_RATE = 0.15  # 15% platform commission

CITIES = {
    "addis": {
        "id": "addis",
        "name": "Addis Ababa",
        "center": {"lat": 9.0300, "lng": 38.7400},
        "base_fare": 75.0,
        "per_km": 32.0,
        "per_min": 4.5,
    },
    "adama": {
        "id": "adama",
        "name": "Adama",
        "center": {"lat": 8.5414, "lng": 39.2689},
        "base_fare": 60.0,
        "per_km": 26.0,
        "per_min": 3.5,
    },
    "bahir_dar": {
        "id": "bahir_dar",
        "name": "Bahir Dar",
        "center": {"lat": 11.5936, "lng": 37.3908},
        "base_fare": 60.0,
        "per_km": 27.0,
        "per_min": 3.5,
    },
    "dire_dawa": {
        "id": "dire_dawa",
        "name": "Dire Dawa",
        "center": {"lat": 9.5931, "lng": 41.8661},
        "base_fare": 60.0,
        "per_km": 27.0,
        "per_min": 3.5,
    },
}

DRIVERS: Dict[str, dict] = {
    "DRV-101": {
        "id": "DRV-101",
        "name": "Abebe Bikila",
        "phone": "+251911223344",
        "city": "adama",
        "vehicle": "Toyota Corolla (ET-AD-4412)",
        "tier": "Comfort",
        "online": True,
        "status": "AVAILABLE",
        "lat": 8.5435,
        "lng": 39.2695,
        "rating": 4.92,
        "earnings_net": 1840.0,
        "commission_paid": 324.7,
    },
    "DRV-102": {
        "id": "DRV-102",
        "name": "Selamawit Tadesse",
        "phone": "+251912334455",
        "city": "addis",
        "vehicle": "Suzuki Dzire (ET-AA-8891)",
        "tier": "Premier",
        "online": True,
        "status": "AVAILABLE",
        "lat": 9.0320,
        "lng": 38.7420,
        "rating": 4.96,
        "earnings_net": 2690.0,
        "commission_paid": 474.7,
    },
    "DRV-103": {
        "id": "DRV-103",
        "name": "Dawit Mekonnen",
        "phone": "+251913445566",
        "city": "bahir_dar",
        "vehicle": "Toyota Vitz (ET-BD-3019)",
        "tier": "Economy",
        "online": True,
        "status": "AVAILABLE",
        "lat": 11.5950,
        "lng": 37.3920,
        "rating": 4.85,
        "earnings_net": 1420.0,
        "commission_paid": 250.6,
    },
    "DRV-104": {
        "id": "DRV-104",
        "name": "Hanna Mohammed",
        "phone": "+251914556677",
        "city": "dire_dawa",
        "vehicle": "Hyundai Accent (ET-DD-5504)",
        "tier": "Comfort",
        "online": True,
        "status": "AVAILABLE",
        "lat": 9.5950,
        "lng": 41.8680,
        "rating": 4.90,
        "earnings_net": 1590.0,
        "commission_paid": 280.6,
    },
}

TRIPS: Dict[str, dict] = {}
NOTIFICATIONS: List[dict] = []
TICKETS: List[dict] = [
    {
        "id": "TCK-901",
        "city": "adama",
        "rider_phone": "+251902682361",
        "subject": "Fare & receipt check — Adama Bole to ASTU",
        "status": "OPEN",
        "created_at": int(time.time()),
    }
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_quote(city_id: str, o_lat: float, o_lng: float, d_lat: float, d_lng: float, tier: str = "Comfort", surge: float = 1.0):
    city = CITIES.get(city_id, CITIES["adama"])
    straight_km = haversine_km(o_lat, o_lng, d_lat, d_lng)
    road_km = max(0.8, round(straight_km * 1.28, 2))
    eta_mins = max(2, int(round(road_km * 3.1)))
    tier_mult = {"Economy": 0.9, "Comfort": 1.0, "Premier": 1.3}.get(tier, 1.0)
    gross = round((city["base_fare"] + road_km * city["per_km"] + eta_mins * city["per_min"]) * tier_mult * surge, 2)
    commission = round(gross * COMMISSION_RATE, 2)
    driver_payout = round(gross - commission, 2)
    return {
        "city": city["id"],
        "distance_km": road_km,
        "eta_minutes": eta_mins,
        "gross_fare": gross,
        "commission_rate": COMMISSION_RATE,
        "platform_commission": commission,
        "driver_payout": driver_payout,
        "currency": "ETB",
    }


def push_notification(recipient_role: Literal["RIDER", "DRIVER", "ADMIN"], recipient_id: str, trip_id: str, title: str, message: str):
    notif = {
        "id": f"NTF-{uuid.uuid4().hex[:8].upper()}",
        "recipient_role": recipient_role,
        "recipient_id": recipient_id,
        "trip_id": trip_id,
        "title": title,
        "message": message,
        "timestamp": int(time.time()),
    }
    NOTIFICATIONS.insert(0, notif)
    return notif


class LocationPing(BaseModel):
    driver_id: str
    lat: float
    lng: float
    distance_delta_km: float = Field(default=0.0, ge=0.0)


class TripRequest(BaseModel):
    city: str = "adama"
    rider_name: str = "Ermias"
    rider_phone: str = "+251902682361"
    origin_label: str
    origin_lat: float
    origin_lng: float
    dest_label: str
    dest_lat: float
    dest_lng: float
    tier: Literal["Economy", "Comfort", "Premier"] = "Comfort"
    payment_method: str = "Telebirr"


class TripStatusUpdate(BaseModel):
    status: Literal["EN_ROUTE_TO_DESTINATION", "REACHED_DESTINATION", "COMPLETED", "CANCELLED"]


class TicketCreate(BaseModel):
    city: str = "adama"
    rider_phone: str
    subject: str


@app.get("/")
async def health():
    return {
        "ok": True,
        "service": "EthioRide Platform API",
        "commission_rate": COMMISSION_RATE,
        "cities": list(CITIES.keys()),
    }


@app.get("/api/cities")
async def list_cities():
    return list(CITIES.values())


@app.get("/api/estimate")
async def get_estimate(
    city: str = "adama",
    o_lat: float = 8.5414,
    o_lng: float = 39.2689,
    d_lat: float = 8.5636,
    d_lng: float = 39.2896,
    tier: str = "Comfort",
):
    return compute_quote(city, o_lat, o_lng, d_lat, d_lng, tier=tier)


@app.post("/api/driver/location")
async def update_driver_location(ping: LocationPing):
    drv = DRIVERS.get(ping.driver_id)
    if not drv:
        raise HTTPException(status_code=404, detail="Driver not found")
    drv["lat"] = ping.lat
    drv["lng"] = ping.lng
    # Update active trip tracked road kilometers if driver is moving
    for trip in TRIPS.values():
        if trip["driver_id"] == ping.driver_id and trip["status"] in ("ACCEPTED", "EN_ROUTE_TO_DESTINATION"):
            trip["tracked_km"] = round(trip.get("tracked_km", 0.0) + ping.distance_delta_km, 3)
    return {"ok": True, "driver": drv}


@app.post("/api/driver/{driver_id}/toggle")
async def toggle_driver_online(driver_id: str, online: bool = True):
    drv = DRIVERS.get(driver_id)
    if not drv:
        raise HTTPException(status_code=404, detail="Driver not found")
    drv["online"] = online
    drv["status"] = "AVAILABLE" if online else "OFFLINE"
    return {"ok": True, "driver": drv}


@app.post("/api/trips/request")
async def request_trip(req: TripRequest):
    quote = compute_quote(req.city, req.origin_lat, req.origin_lng, req.dest_lat, req.dest_lng, tier=req.tier)
    available = [
        d for d in DRIVERS.values()
        if d["online"] and d["status"] == "AVAILABLE"
    ]
    available.sort(key=lambda d: haversine_km(req.origin_lat, req.origin_lng, d["lat"], d["lng"]))
    assigned = available[0] if available else None
    if not assigned:
        raise HTTPException(status_code=409, detail="No online driver available right now")

    trip_id = f"TRP-{uuid.uuid4().hex[:7].upper()}"
    assigned["status"] = "ON_TRIP"
    trip = {
        "id": trip_id,
        "city": req.city,
        "rider_name": req.rider_name,
        "rider_phone": req.rider_phone,
        "driver_id": assigned["id"],
        "driver_name": assigned["name"],
        "vehicle": assigned["vehicle"],
        "origin_label": req.origin_label,
        "dest_label": req.dest_label,
        "tier": req.tier,
        "payment_method": req.payment_method,
        "estimated_km": quote["distance_km"],
        "tracked_km": 0.0,
        "gross_fare": quote["gross_fare"],
        "commission_rate": COMMISSION_RATE,
        "platform_commission": quote["platform_commission"],
        "driver_payout": quote["driver_payout"],
        "currency": "ETB",
        "status": "ACCEPTED",
        "created_at": int(time.time()),
    }
    TRIPS[trip_id] = trip

    push_notification(
        "RIDER",
        req.rider_phone,
        trip_id,
        "Driver Assigned",
        f"{assigned['name']} ({assigned['vehicle']}) accepted your ride to {req.dest_label}.",
    )
    push_notification(
        "DRIVER",
        assigned["id"],
        trip_id,
        "New Ride Assigned",
        f"Pick up {req.rider_name} from {req.origin_label} → {req.dest_label} (Net: ETB {quote['driver_payout']}).",
    )
    return {"ok": True, "trip": trip}


@app.post("/api/trips/{trip_id}/status")
async def update_trip_status(trip_id: str, body: TripStatusUpdate):
    trip = TRIPS.get(trip_id)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    trip["status"] = body.status
    drv = DRIVERS.get(trip["driver_id"])

    if body.status == "EN_ROUTE_TO_DESTINATION":
        push_notification(
            "RIDER",
            trip["rider_phone"],
            trip_id,
            "Moving Toward Destination",
            f"Your ride has started moving toward {trip['dest_label']}. Live km tracking is active.",
        )
    elif body.status == "REACHED_DESTINATION":
        push_notification(
            "RIDER",
            trip["rider_phone"],
            trip_id,
            "Reached Destination",
            f"You have reached {trip['dest_label']}. Fare: ETB {trip['gross_fare']:.2f} via {trip['payment_method']}.",
        )
    elif body.status == "COMPLETED":
        if drv:
            drv["status"] = "AVAILABLE"
            drv["earnings_net"] = round(drv["earnings_net"] + trip["driver_payout"], 2)
            drv["commission_paid"] = round(drv["commission_paid"] + trip["platform_commission"], 2)
        push_notification(
            "RIDER",
            trip["rider_phone"],
            trip_id,
            "Trip Completed",
            f"Trip to {trip['dest_label']} completed. Paid ETB {trip['gross_fare']:.2f} (15% commission settled).",
        )
    elif body.status == "CANCELLED":
        if drv:
            drv["status"] = "AVAILABLE"
        push_notification(
            "RIDER",
            trip["rider_phone"],
            trip_id,
            "Trip Cancelled",
            f"Trip {trip_id} to {trip['dest_label']} was cancelled.",
        )

    return {"ok": True, "trip": trip}


@app.get("/api/notifications")
async def get_notifications(limit: int = Query(default=30, le=100)):
    return NOTIFICATIONS[:limit]


@app.get("/api/admin/overview")
async def admin_overview():
    total_gross = round(sum(t["gross_fare"] for t in TRIPS.values() if t["status"] == "COMPLETED"), 2)
    total_comm = round(sum(t["platform_commission"] for t in TRIPS.values() if t["status"] == "COMPLETED"), 2)
    total_payouts = round(sum(t["driver_payout"] for t in TRIPS.values() if t["status"] == "COMPLETED"), 2)
    return {
        "commission_rate": COMMISSION_RATE,
        "drivers": list(DRIVERS.values()),
        "trips": list(TRIPS.values()),
        "tickets": TICKETS,
        "totals": {
            "completed_gross_etb": total_gross,
            "platform_commission_15pct_etb": total_comm,
            "driver_net_payout_85pct_etb": total_payouts,
        },
    }


@app.post("/api/admin/tickets")
async def create_ticket(t: TicketCreate):
    item = {
        "id": f"TCK-{uuid.uuid4().hex[:5].upper()}",
        "city": t.city,
        "rider_phone": t.rider_phone,
        "subject": t.subject,
        "status": "OPEN",
        "created_at": int(time.time()),
    }
    TICKETS.insert(0, item)
    return {"ok": True, "ticket": item}
