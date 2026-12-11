"""NearbyPlacesService: identifies real nearby hospitals, police stations, and fire stations."""

from __future__ import annotations

import asyncio
import logging
import math
from typing import Any, Optional

import httpx

from backend.app.config import get_settings

logger = logging.getLogger("saathi.nearby_places")

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# The main public server is often overloaded; mirrors are queried at the same time and the first good answer wins.
OVERPASS_MIRRORS = (
    OVERPASS_URL,
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
GOOGLE_PLACES_TEXT_URL = "https://places.googleapis.com/v1/places:searchNearby"


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def _format_osm_address(tags: dict[str, Any]) -> str:
    parts = [
        tags.get("addr:housenumber"),
        tags.get("addr:street"),
        tags.get("addr:suburb") or tags.get("addr:neighbourhood"),
        tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:district"),
        tags.get("addr:postcode"),
    ]
    joined = ", ".join(str(p).strip() for p in parts if p)
    return joined or tags.get("addr:full") or "Address details available on map"


def _maps_directions_url(dest_lat: float, dest_lon: float, origin_lat: float, origin_lon: float) -> str:
    return (
        f"https://www.google.com/maps/dir/?api=1"
        f"&origin={origin_lat:.6f},{origin_lon:.6f}"
        f"&destination={dest_lat:.6f},{dest_lon:.6f}"
    )


async def _query_overpass(
    lat: float,
    lon: float,
    radius_meters: int,
    category: str,
) -> tuple[list[dict[str, Any]], Optional[str]]:
    amenity_filter = {
        "hospital": "hospital",
        "police": "police",
        "fire_station": "fire_station",
    }.get(category, "hospital|police|fire_station")

    query = (
        f"[out:json][timeout:20];"
        f"(nwr[\"amenity\"~\"^({amenity_filter})$\"](around:{radius_meters},{lat},{lon}););"
        f"out center 30;"
    )

    async def _ask(client: httpx.AsyncClient, url: str) -> list[dict[str, Any]]:
        resp = await client.post(url, data={"data": query}, headers={"User-Agent": "SAATHI-AI/3.0"})
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code}")
        payload = resp.json()  # mirrors sometimes return an HTML error page -> raises
        if "elements" not in payload:
            raise RuntimeError("no elements in response")
        return payload["elements"] or []

    elements: Optional[list[dict[str, Any]]] = None
    failures: list[str] = []
    async with httpx.AsyncClient(timeout=25.0) as client:
        tasks = {asyncio.create_task(_ask(client, url)): url for url in OVERPASS_MIRRORS}
        pending = set(tasks)
        try:
            while pending and elements is None:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    host = tasks[task].split("/")[2]
                    try:
                        elements = task.result()
                        logger.info("Nearby facilities answered by %s", host)
                        break
                    except Exception as exc:
                        failures.append(f"{host}: {type(exc).__name__} {exc}".strip())
        finally:
            for task in pending:
                task.cancel()
    if elements is None:
        logger.warning("All Overpass servers failed: %s", "; ".join(failures))
        return [], (
            "The free map service is busy right now. Please try again in a minute, "
            "or call 112 / 108 directly if this is an emergency."
        )

    results: list[dict[str, Any]] = []
    for el in elements:
        tags = el.get("tags") or {}
        name = (tags.get("name") or "").strip()
        if not name:
            continue
        el_lat = el.get("lat") or (el.get("center") or {}).get("lat")
        el_lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if el_lat is None or el_lon is None:
            continue
        dist_m = haversine_meters(lat, lon, float(el_lat), float(el_lon))
        phone = tags.get("phone") or tags.get("contact:phone") or tags.get("emergency:phone")
        amenity = tags.get("amenity", "facility")
        results.append(
            {
                "name": name,
                "category": amenity,
                "address": _format_osm_address(tags),
                "distance_meters": dist_m,
                "distance_km": round(dist_m / 1000.0, 2),
                "phone": str(phone).strip() if phone else None,
                "latitude": float(el_lat),
                "longitude": float(el_lon),
                "directions_url": _maps_directions_url(float(el_lat), float(el_lon), lat, lon),
                "source": "OpenStreetMap Overpass (Verified POI)",
            }
        )

    results.sort(key=lambda r: r["distance_meters"])
    return results[:18], None


async def _query_google_places(
    api_key: str,
    lat: float,
    lon: float,
    radius_meters: int,
    category: str,
) -> tuple[list[dict[str, Any]], Optional[str]]:
    type_map = {
        "hospital": ["hospital"],
        "police": ["police"],
        "fire_station": ["fire_station"],
    }
    included = type_map.get(category, ["hospital", "police", "fire_station"])
    body = {
        "includedTypes": included,
        "maxResultCount": 15,
        "locationRestriction": {
            "circle": {
                "center": {"latitude": lat, "longitude": lon},
                "radius": float(radius_meters),
            }
        },
    }
    headers = {
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "places.displayName,places.formattedAddress,places.location,"
            "places.nationalPhoneNumber,places.primaryType"
        ),
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(GOOGLE_PLACES_TEXT_URL, json=body, headers=headers)
        if resp.status_code != 200:
            return [], f"Google Places returned HTTP {resp.status_code}."
        places = (resp.json() or {}).get("places") or []
    except Exception as exc:
        logger.warning("Google Places lookup failed: %s", exc)
        return [], f"Google Places request failed: {exc}"

    results: list[dict[str, Any]] = []
    for p in places:
        loc = p.get("location") or {}
        p_lat = loc.get("latitude")
        p_lon = loc.get("longitude")
        name = ((p.get("displayName") or {}).get("text") or "").strip()
        if not name or p_lat is None or p_lon is None:
            continue
        dist_m = haversine_meters(lat, lon, float(p_lat), float(p_lon))
        results.append(
            {
                "name": name,
                "category": p.get("primaryType") or "facility",
                "address": p.get("formattedAddress") or "Address unavailable",
                "distance_meters": dist_m,
                "distance_km": round(dist_m / 1000.0, 2),
                "phone": p.get("nationalPhoneNumber"),
                "latitude": float(p_lat),
                "longitude": float(p_lon),
                "directions_url": _maps_directions_url(float(p_lat), float(p_lon), lat, lon),
                "source": "Google Places API",
            }
        )
    results.sort(key=lambda r: r["distance_meters"])
    return results, None


async def find_nearby_emergency_facilities(
    latitude: float,
    longitude: float,
    radius_meters: int = 5000,
    category: str = "all",
) -> dict[str, Any]:
    """Return verified nearby hospitals, police stations, and fire stations without private data leaks."""
    safe_radius = max(500, min(radius_meters, 25000))
    safe_cat = category if category in ("all", "hospital", "police", "fire_station") else "all"
    settings = get_settings()

    places_key = (settings.GOOGLE_PLACES_API_KEY or "").strip()
    provider_used = "openstreetmap_overpass"
    facilities: list[dict[str, Any]] = []
    err: Optional[str] = None

    if places_key:
        facilities, err = await _query_google_places(places_key, latitude, longitude, safe_radius, safe_cat)
        if facilities:
            provider_used = "google_places"

    if not facilities:
        facilities, err = await _query_overpass(latitude, longitude, safe_radius, safe_cat)
        provider_used = "openstreetmap_overpass"

    return {
        "latitude": latitude,
        "longitude": longitude,
        "radius_meters": safe_radius,
        "provider": provider_used,
        "facilities": facilities,
        "error": err if not facilities else None,
        "safety_note": (
            "SAATHI AI never shares private user details automatically with nearby facilities. "
            "Use Directions or the verified facility phone number directly if you need assistance."
        ),
    }
