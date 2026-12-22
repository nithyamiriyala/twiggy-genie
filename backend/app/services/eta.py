"""Haversine distance and delivery ETA computation from restaurant coordinates."""

import math

AVERAGE_DELIVERY_SPEED_KMH = 22.0
MIN_TRAVEL_MINUTES = 5
EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(EARTH_RADIUS_KM * c, 2)


def estimate_eta(
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float,
    user_lng: float,
    prep_minutes: int,
) -> tuple[float, int]:
    """Return `(distance_km, eta_minutes)` where ETA = prep + travel time."""
    distance_km = haversine_km(restaurant_lat, restaurant_lng, user_lat, user_lng)
    travel_minutes = max(MIN_TRAVEL_MINUTES, round((distance_km / AVERAGE_DELIVERY_SPEED_KMH) * 60))
    return distance_km, int(prep_minutes + travel_minutes)
