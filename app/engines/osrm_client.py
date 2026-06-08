import os
import math
import requests


# ========== HAVERSINE (universal fallback) ==========

def haversine_distance(lat1, lng1, lat2, lng2):
    """Straight-line distance between two GPS points in km (Haversine formula)."""
    R = 6371  # Earth's radius in km
    lat1, lat2 = math.radians(lat1), math.radians(lat2)
    dlat = lat2 - lat1
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return R * c


def haversine_estimate(lat1, lng1, lat2, lng2, speed_kmh=25.0):
    """Fallback estimate using Haversine with urban road factor."""
    straight_line = haversine_distance(lat1, lng1, lat2, lng2)
    road_distance = straight_line * 1.4
    duration_seconds = (road_distance / speed_kmh) * 3600
    return {
        "distance_km": round(road_distance, 2),
        "duration_seconds": round(duration_seconds),
        "source": "haversine"
    }


# ========== PROVIDER SELECTION ==========

def _get_provider():
    """Read the routing provider from environment. Defaults to OSRM."""
    return os.environ.get("ROUTING_PROVIDER", "osrm").lower()


# ========== OSRM PROVIDER (free, default) ==========

OSRM_BASE_URL = "http://router.project-osrm.org"


def _osrm_route(lat1, lng1, lat2, lng2, speed_kmh):
    url = f"{OSRM_BASE_URL}/route/v1/driving/{lng1},{lat1};{lng2},{lat2}"
    params = {"overview": "full", "geometries": "geojson"}
    response = requests.get(url, params=params, timeout=5)
    data = response.json()

    if data.get("code") != "Ok":
        raise Exception("OSRM route failed")

    route = data["routes"][0]
    return {
        "distance_km": round(route["distance"] / 1000, 2),
        "duration_seconds": round(route["duration"]),
        "geometry": route["geometry"],
        "source": "osrm"
    }


def _osrm_matrix(points, speed_kmh):
    coords = ";".join([f"{lng},{lat}" for lat, lng in points])
    url = f"{OSRM_BASE_URL}/table/v1/driving/{coords}"
    params = {"annotations": "distance,duration"}
    response = requests.get(url, params=params, timeout=10)
    data = response.json()

    if data.get("code") != "Ok":
        raise Exception("OSRM table failed")

    distance_matrix = [[round(d / 1000, 2) for d in row] for row in data["distances"]]
    duration_matrix = [[round(d) for d in row] for row in data["durations"]]
    return {
        "distance_matrix": distance_matrix,
        "duration_matrix": duration_matrix,
        "source": "osrm"
    }


# ========== GOOGLE DISTANCE MATRIX PROVIDER (paid, optional) ==========
# To enable: set ROUTING_PROVIDER=google and GOOGLE_MAPS_API_KEY in .env
# Uses the Google Distance Matrix API.

GOOGLE_MATRIX_URL = "https://maps.googleapis.com/maps/api/distancematrix/json"


def _google_route(lat1, lng1, lat2, lng2, speed_kmh):
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not api_key:
        raise Exception("GOOGLE_MAPS_API_KEY not set")

    params = {
        "origins": f"{lat1},{lng1}",
        "destinations": f"{lat2},{lng2}",
        "mode": "driving",
        "key": api_key
    }
    response = requests.get(GOOGLE_MATRIX_URL, params=params, timeout=5)
    data = response.json()

    if data.get("status") != "OK":
        raise Exception(f"Google Matrix failed: {data.get('status')}")

    element = data["rows"][0]["elements"][0]
    if element.get("status") != "OK":
        raise Exception(f"Google element failed: {element.get('status')}")

    return {
        "distance_km": round(element["distance"]["value"] / 1000, 2),
        "duration_seconds": element["duration"]["value"],
        "source": "google"
    }


def _google_matrix(points, speed_kmh):
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not api_key:
        raise Exception("GOOGLE_MAPS_API_KEY not set")

    locations = "|".join([f"{lat},{lng}" for lat, lng in points])
    params = {
        "origins": locations,
        "destinations": locations,
        "mode": "driving",
        "key": api_key
    }
    response = requests.get(GOOGLE_MATRIX_URL, params=params, timeout=10)
    data = response.json()

    if data.get("status") != "OK":
        raise Exception(f"Google Matrix failed: {data.get('status')}")

    distance_matrix = []
    duration_matrix = []
    for row in data["rows"]:
        dist_row = []
        dur_row = []
        for element in row["elements"]:
            if element.get("status") == "OK":
                dist_row.append(round(element["distance"]["value"] / 1000, 2))
                dur_row.append(element["duration"]["value"])
            else:
                dist_row.append(0)
                dur_row.append(0)
        distance_matrix.append(dist_row)
        duration_matrix.append(dur_row)

    return {
        "distance_matrix": distance_matrix,
        "duration_matrix": duration_matrix,
        "source": "google"
    }


# ========== PUBLIC INTERFACE (provider-agnostic) ==========
# The rest of the app calls ONLY these two functions.
# They don't know or care which provider is behind them.

def get_route(lat1, lng1, lat2, lng2, speed_kmh=25.0):
    """
    Get road distance and duration between two points.
    Tries the configured provider, falls back to Haversine on any failure.
    """
    provider = _get_provider()
    try:
        if provider == "google":
            return _google_route(lat1, lng1, lat2, lng2, speed_kmh)
        else:
            return _osrm_route(lat1, lng1, lat2, lng2, speed_kmh)
    except Exception:
        return haversine_estimate(lat1, lng1, lat2, lng2, speed_kmh)


def get_distance_matrix(points, speed_kmh=25.0):
    """
    Get distance/duration matrix between multiple points.
    points = list of (lat, lng) tuples.
    Tries the configured provider, falls back to Haversine on any failure.
    """
    provider = _get_provider()
    try:
        if provider == "google":
            return _google_matrix(points, speed_kmh)
        else:
            return _osrm_matrix(points, speed_kmh)
    except Exception:
        # Haversine fallback for the full matrix
        n = len(points)
        distance_matrix = []
        duration_matrix = []
        for i in range(n):
            dist_row = []
            dur_row = []
            for j in range(n):
                if i == j:
                    dist_row.append(0)
                    dur_row.append(0)
                else:
                    est = haversine_estimate(
                        points[i][0], points[i][1],
                        points[j][0], points[j][1],
                        speed_kmh
                    )
                    dist_row.append(est["distance_km"])
                    dur_row.append(est["duration_seconds"])
            distance_matrix.append(dist_row)
            duration_matrix.append(dur_row)
        return {
            "distance_matrix": distance_matrix,
            "duration_matrix": duration_matrix,
            "source": "haversine"
        }