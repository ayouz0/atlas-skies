import math

# elevation in feet: tenerife north is at 2076ft, a fixed "below 300ft" rule would never see it land
AIRPORTS = {
    "GCLP": {"name": "Gran Canaria", "lat": 27.9319, "lon": -15.3866, "elev": 24},
    "GCTS": {"name": "Tenerife South", "lat": 28.0445, "lon": -16.5725, "elev": 209},
    "GCXO": {"name": "Tenerife North", "lat": 28.4827, "lon": -16.3415, "elev": 2076},
    "GCRR": {"name": "Lanzarote", "lat": 28.9455, "lon": -13.6052, "elev": 47},
    "GCFV": {"name": "Fuerteventura", "lat": 28.4527, "lon": -13.8638, "elev": 85},
}

# lat_min, lon_min, lat_max, lon_max
MOROCCO = (27.6, -13.3, 35.95, -0.95)
MAP_BOX = (26.5, -19.0, 36.5, -0.5)   # morocco + the canaries, what the live map shows


def km(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))


def bearing(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    y = math.sin((lon2 - lon1) * p) * math.cos(lat2 * p)
    x = math.cos(lat1 * p) * math.sin(lat2 * p) - math.sin(lat1 * p) * math.cos(lat2 * p) * math.cos((lon2 - lon1) * p)
    return (math.atan2(y, x) / p + 360) % 360


def in_box(lat, lon, box):
    return box[0] <= lat <= box[2] and box[1] <= lon <= box[3]
