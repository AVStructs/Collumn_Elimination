"""CSV parsing and validation for locations upload."""

import csv
import io
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from pydantic import BaseModel, Field


class LocationRow(BaseModel):
    """Validated row from locations CSV."""

    location_id: str = Field(..., min_length=1, max_length=100)
    address: str = Field(default="")
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    demand: float = Field(..., ge=0)
    is_depot: bool = False


def _parse_bool(s: str) -> bool:
    s = (s or "").strip().lower()
    return s in ("true", "1", "yes", "y")


def _parse_float(s: str) -> Optional[float]:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return float(Decimal(s))
    except (InvalidOperation, ValueError):
        return None


def parse_locations_csv(content: bytes) -> list[dict[str, Any]]:
    """
    Parse locations CSV bytes into list of dicts.
    Expected columns: location_id, address, latitude, longitude, demand, is_depot.
    """
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for row in reader:
        loc_id = (row.get("location_id") or "").strip()
        address = (row.get("address") or "").strip()
        lat = _parse_float(row.get("latitude"))
        lng = _parse_float(row.get("longitude"))
        demand_s = (row.get("demand") or "0").strip()
        try:
            demand = float(Decimal(demand_s))
        except (InvalidOperation, ValueError):
            demand = 0.0
        is_depot = _parse_bool(row.get("is_depot") or "false")
        rows.append({
            "location_id": loc_id or f"row_{len(rows)+1}",
            "address": address,
            "latitude": lat,
            "longitude": lng,
            "demand": demand,
            "is_depot": is_depot,
        })
    return rows


class ValidationError(Exception):
    """Raised when locations or fleet config fail validation."""

    def __init__(self, message: str, details: list[str] | None = None):
        self.message = message
        self.details = details or []
        super().__init__(message)


def validate_locations(
    rows: list[dict[str, Any]],
    num_vehicles: int,
    vehicle_capacity: float,
) -> list[LocationRow]:
    """
    Validate parsed location rows and fleet params.
    Raises ValidationError if invalid.
    Returns list of LocationRow.
    """
    details: list[str] = []
    if num_vehicles < 1:
        details.append("num_vehicles must be a positive integer.")
    if vehicle_capacity <= 0:
        details.append("vehicle_capacity must be positive.")

    if not rows:
        details.append("At least one location row is required.")
        raise ValidationError("Validation failed.", details=details)

    depot_count = sum(1 for r in rows if r.get("is_depot"))
    if depot_count != 1:
        details.append(f"Exactly one row must have is_depot=true (found {depot_count}).")

    total_demand = 0.0
    validated: list[LocationRow] = []
    for i, r in enumerate(rows):
        if r["demand"] < 0:
            details.append(f"Row {i+1}: demand must be >= 0.")
        total_demand += r["demand"]
        has_coords = r["latitude"] is not None and r["longitude"] is not None
        has_address = bool((r.get("address") or "").strip())
        if not has_coords and not has_address:
            details.append(f"Row {i+1} (location_id={r['location_id']}): provide either address or both latitude and longitude.")
        try:
            validated.append(LocationRow(
                location_id=r["location_id"],
                address=r.get("address") or "",
                latitude=r.get("latitude"),
                longitude=r.get("longitude"),
                demand=r["demand"],
                is_depot=r.get("is_depot", False),
            ))
        except Exception as e:
            details.append(f"Row {i+1}: {e}")

    if total_demand > num_vehicles * vehicle_capacity:
        details.append(
            f"Total demand ({total_demand}) exceeds total capacity (K*Q = {num_vehicles * vehicle_capacity})."
        )

    if details:
        raise ValidationError("Validation failed.", details=details)

    return validated
