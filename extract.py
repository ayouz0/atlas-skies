# pulls one day of adsb.lol history (a ~3GB tar split in parts, on github releases)
# and keeps two things, streaming, nothing big ever touches the disk:
#
#   data/arrivals-DAY.jsonl   every landing at a canary islands airport, with the track
#                             of the last 3 hours before touchdown (training data)
#   data/morocco-DAY.jsonl    every aircraft over morocco, one point per minute (the map / stats)
#
#   python3 extract.py 2026.12.12
import gzip, json, sys, tarfile, urllib.request

from geo import AIRPORTS, MOROCCO, in_box, km

REPO = "https://github.com/adsblol/globe_history_2026/releases/download"
TOUCH_KM = 6          # a low point this close to the runway is a landing
LOOKBACK = 3 * 3600   # seconds of track kept before touchdown


class Parts:
    # glue tar.aa, tar.ab, ... into one readable stream
    def __init__(self, urls):
        self.urls, self.cur = list(urls), None

    def read(self, n=-1):
        while True:
            if self.cur is None:
                if not self.urls:
                    return b""
                self.cur = urllib.request.urlopen(self.urls.pop(0), timeout=120)
            b = self.cur.read(n)
            if b:
                return b
            self.cur = None


def parts(day):
    tag = f"v{day}-planes-readsb-prod-0"
    out = []
    for s in ("aa", "ab", "ac", "ad"):
        u = f"{REPO}/{tag}/{tag}.tar.{s}"
        try:
            urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=60)
        except Exception:
            break
        out.append(u)
    return out


def landings(pts):
    """yields (airport code, index of touchdown) for every landing in a trace.
    readsb points: [t, lat, lon, alt ("ground" or ft), gs, track, vrate]"""
    airborne = False
    for i, p in enumerate(pts):
        if p[1] is None:
            continue
        alt = p[3]
        if alt != "ground" and isinstance(alt, (int, float)):
            for code, ap in AIRPORTS.items():
                # low enough above THIS airport (tenerife north sits at 2000ft)
                if alt <= ap["elev"] + 300 and km(p[1], p[2], ap["lat"], ap["lon"]) < TOUCH_KM and airborne:
                    yield code, i
                    airborne = False
                    break
            else:
                if alt > 3000:
                    airborne = True
        elif alt == "ground":
            for code, ap in AIRPORTS.items():
                if airborne and km(p[1], p[2], ap["lat"], ap["lon"]) < TOUCH_KM:
                    yield code, i
                    break
            airborne = False

