import math

EARTH_RADIUS_M = 6_371_000.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def circle_points(lat: float, lon: float, radius_m: float, n: int = 72) -> tuple[list[float], list[float]]:
    lats: list[float] = []
    lons: list[float] = []
    for i in range(n + 1):
        angle = 2 * math.pi * i / n
        dlat = (radius_m * math.cos(angle)) / 111_320.0
        dlon = (radius_m * math.sin(angle)) / (111_320.0 * math.cos(math.radians(lat)))
        lats.append(lat + dlat)
        lons.append(lon + dlon)
    return lats, lons


def inside_geofence(lat: float, lon: float, centre_lat: float, centre_lon: float, radius_m: float) -> bool:
    return haversine_m(lat, lon, centre_lat, centre_lon) <= radius_m
