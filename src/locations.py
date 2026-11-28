"""
DownTime: where things are in Durham and how long it takes to walk between them.

Coordinates are approximate (good enough for walking-time estimates in a demo).
"""

from math import radians, sin, cos, asin, sqrt

# Uni buildings students have lectures in  (lat, lon)
BUILDINGS = {
    "Bill Bryson Library":               (54.7685, -1.5740),
    "Business School (Mill Hill Lane)":  (54.7638, -1.5865),
    "Calman Learning Centre":            (54.7677, -1.5729),
    "Durham Castle / Palace Green":      (54.7752, -1.5765),
    "Elvet Riverside":                   (54.7730, -1.5715),
    "Law School (Palatine Centre)":      (54.7700, -1.5760),
    "MCS Building":                      (54.7670, -1.5720),
    "Science Site (Chemistry/Physics)":  (54.7665, -1.5750),
    "Teaching and Learning Centre":      (54.7640, -1.5770),
}

# Businesses on DownTime  (lat, lon). Add any new business Liam creates here.
BUSINESSES = {
    "Durham Padel Club":    (54.7790, -1.5690),
    "Riverside Padel":      (54.7800, -1.5620),
    "Claypath Hair Studio": (54.7780, -1.5720),
    "Viaduct Nails":        (54.7790, -1.5800),
}

DEFAULT_START = "Bill Bryson Library"  # where we assume you are if you have no lecture before

WALK_METRES_PER_MIN = 80   # normal walking pace
ROUTE_FACTOR = 1.3         # streets aren't straight lines


def distance_m(a, b):
    """Straight-line distance in metres between two (lat, lon) points (haversine)."""
    lat1, lon1 = map(radians, a)
    lat2, lon2 = map(radians, b)
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * asin(sqrt(h))


def walk_minutes(building, business):
    """Walking minutes from a uni building to a business. None if we don't know where the business is."""
    if building not in BUILDINGS or business not in BUSINESSES:
        return None
    metres = distance_m(BUILDINGS[building], BUSINESSES[business]) * ROUTE_FACTOR
    return max(1, round(metres / WALK_METRES_PER_MIN))
