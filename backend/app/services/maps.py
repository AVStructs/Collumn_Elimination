"""Geocoding and Distance Matrix. Supports Google (with key) and free Nominatim + haversine."""

import math
import time
from typing import Optional

import httpx

from app.config import settings

_NOMINATIM_LAST_CALL: float = 0.0
_NOMINATIM_MIN_INTERVAL: float = 1.1


def _lat_lng_str(lat: float, lng: float) -> str:
    return f"{lat},{lng}"


def _geocode_nominatim(address: str) -> Optional[tuple[float, float]]:
    """Resolve address using OpenStreetMap Nominatim (free, no API key). 1 req/sec."""
    global _NOMINATIM_LAST_CALL
    now = time.monotonic()
    elapsed = now - _NOMINATIM_LAST_CALL
    if elapsed < _NOMINATIM_MIN_INTERVAL:
        time.sleep(_NOMINATIM_MIN_INTERVAL - elapsed)
    _NOMINATIM_LAST_CALL = time.monotonic()
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": address, "format": "json", "limit": 1}
    headers = {"User-Agent": "VRP-Optimizer/1.0 (testing)"}
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, params=params, headers=headers)
            r.raise_for_status()
            data = r.json()
            if not data or not isinstance(data, list):
                return None
            first = data[0]
            lat = first.get("lat")
            lon = first.get("lon")
            if lat is None or lon is None:
                return None
            return (float(lat), float(lon))
    except Exception:
        return None


def _geocode_google(address: str) -> Optional[tuple[float, float]]:
    """Resolve address using Google Geocoding API (requires API key)."""
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {"address": address, "key": settings.google_maps_api_key}
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.get(url, params=params)
            r.raise_for_status()
            data = r.json()
            if data.get("status") != "OK" or not data.get("results"):
                return None
            loc = data["results"][0]["geometry"]["location"]
            return (float(loc["lat"]), float(loc["lng"]))
    except Exception:
        return None


def geocode_address(address: str) -> Optional[tuple[float, float]]:
    """
    Resolve address to (latitude, longitude).
    Uses Nominatim (free) when no Google key; otherwise Google.
    """
    address = (address or "").strip()
    if not address:
        return None
    if settings.google_maps_api_key and settings.geocoding_provider.lower() == "google":
        return _geocode_google(address)
    return _geocode_nominatim(address)


def fetch_distance_matrix_batch(
    origins: list[tuple[float, float]],
    destinations: list[tuple[float, float]],
) -> list[list[Optional[int]]]:
    """
    Fetch travel time (seconds) matrix for one batch of origins x destinations.
    Returns matrix[origin_idx][dest_idx] = duration_seconds or None.
    """
    if not settings.google_maps_api_key or not origins or not destinations:
        return []
    url = "https://maps.googleapis.com/maps/api/distancematrix/json"
    orig_str = "|".join(_lat_lng_str(lat, lng) for lat, lng in origins)
    dest_str = "|".join(_lat_lng_str(lat, lng) for lat, lng in destinations)
    params = {
        "origins": orig_str,
        "destinations": dest_str,
        "mode": "driving",
        "key": settings.google_maps_api_key,
    }
    try:
        with httpx.Client(timeout=30.0) as client:
            r = client.get(url, params=params)
            r.raise_for_status()
            data = r.json()
            if data.get("status") != "OK":
                return []
            rows = data.get("rows", [])
            result = []
            for row in rows:
                result_row = []
                for el in row.get("elements", []):
                    if el.get("status") != "OK":
                        result_row.append(None)
                        continue
                    dur = el.get("duration_in_traffic") or el.get("duration")
                    if dur:
                        result_row.append(int(dur.get("value", 0)))
                    else:
                        result_row.append(None)
                result.append(result_row)
            return result
    except Exception:
        return []


def fetch_full_matrix(
    points: list[tuple[float, float]],
    batch_size: Optional[int] = None,
) -> list[list[int]]:
    """
    Fetch full n x n travel time matrix. Returns matrix[i][j] in seconds.
    With no Google API key: uses straight-line (haversine) distance as proxy for
    travel time (free, suitable for testing). With key: uses Google Distance Matrix.
    """
    n = len(points)
    batch_size = batch_size or settings.maps_batch_size
    if not points:
        return []

    def haversine_seconds(i: int, j: int) -> int:
        if i == j:
            return 0
        lat1, lng1 = points[i]
        lat2, lng2 = points[j]
        R = 6371000
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlam = math.radians(lng2 - lng1)
        a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        meters = R * c
        return int(meters / 10.0)

    matrix = [[0] * n for _ in range(n)]
    if not settings.google_maps_api_key:
        for i in range(n):
            for j in range(n):
                matrix[i][j] = haversine_seconds(i, j)
        return matrix

    for o_start in range(0, n, batch_size):
        o_end = min(o_start + batch_size, n)
        origs = [points[i] for i in range(o_start, o_end)]
        for d_start in range(0, n, batch_size):
            d_end = min(d_start + batch_size, n)
            dests = [points[j] for j in range(d_start, d_end)]
            batch = fetch_distance_matrix_batch(origs, dests)
            for oi, i in enumerate(range(o_start, o_end)):
                for dj, j in enumerate(range(d_start, d_end)):
                    if oi < len(batch) and dj < len(batch[oi]) and batch[oi][dj] is not None:
                        matrix[i][j] = batch[oi][dj]
                    else:
                        matrix[i][j] = haversine_seconds(i, j)
    return matrix
