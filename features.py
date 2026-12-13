# turns "where a plane is right now + the last couple of minutes" into the numbers the
# model sees. used by train.py on history AND by server.py on live data, so the two
# can never drift apart.
from geo import AIRPORTS, bearing, km

CODES = list(AIRPORTS)
FAMILIES = ["A32x", "B73x", "ATR", "widebody", "other"]
COLUMNS = ["dist_km", "alt_ft", "gs_kt", "vrate_fpm", "vrate_2min", "gs_change_2min", "off_track_deg",
           "naive_min", "hour_utc", "airport", "family"]
CATEGORICAL = [COLUMNS.index("airport"), COLUMNS.index("family")]


def family(t: str | None) -> int:
    t = (t or "").upper()
    if t.startswith(("A31", "A32", "A20N", "A21N")):
        return 0
    if t.startswith("B73") or t.startswith("B3"):
        return 1
    if t.startswith(("AT4", "AT7", "AT")):
        return 2   # binter flies a lot of these between the islands
    if t.startswith(("A33", "A34", "A35", "A38", "B74", "B76", "B77", "B78")):
        return 3
    return 4


def row(p, history, airport: str, actype: str | None):
    """p = [t, lat, lon, alt, gs, track, vrate], history = points from the 2 minutes before p.
    returns None when the point is useless (no speed, on the ground...)"""
    t, lat, lon, alt, gs, track, vrate = p
    if not isinstance(alt, (int, float)) or not gs or gs < 60 or track is None:
        return None
    ap = AIRPORTS[airport]
    d = km(lat, lon, ap["lat"], ap["lon"])
    # how far off "straight at the runway" the plane is pointing: 0 = straight in,
    # 90+ = flying a downwind leg or holding
    off = abs((bearing(lat, lon, ap["lat"], ap["lon"]) - track + 180) % 360 - 180)
    vr = [h[6] for h in history if isinstance(h[6], (int, float))]
    gss = [h[4] for h in history if h[4]]
    return [
        d, alt, gs, vrate or 0,
        sum(vr) / len(vr) if vr else (vrate or 0),
        gs - gss[0] if gss else 0,
        off,
        d / (gs * 1.852) * 60,          # the "just divide distance by speed" answer, in minutes
        (t // 3600) % 24,
        CODES.index(airport),
        family(actype),
    ]
