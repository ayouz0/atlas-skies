# live map of the sky over morocco and the canary islands, with a predicted landing
# time for every plane that looks like it's coming down into one of the islands.
#
#   python server.py                              live, then open http://localhost:8000
#   python server.py --replay 2026-12-12T10:30    replay a downloaded day, 10x speed
#
# polls api.adsb.lol (open data, no key) every POLL seconds, keeps a short history per
# aircraft for the "last 2 minutes" features, runs the model from train.py.
import bisect
import calendar
import glob
import json
import os
import pickle
import sys
import threading
import time
import urllib.request
from collections import defaultdict, deque
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from features import row
from geo import AIRPORTS, MAP_BOX, MOROCCO, bearing, in_box, km

POLL = 10
# adsb.lol answers "everything within N nautical miles of a point", max 250
AREAS = [(31.5, -7.0, 250), (28.3, -15.5, 200)]
API = "https://api.adsb.lol/v2/lat/{}/lon/{}/dist/{}"

model = pickle.load(open("model.pkl", "rb")) if os.path.exists("model.pkl") else None
history = defaultdict(lambda: deque(maxlen=30))   # hex -> last ~5 min of points
state = {"flights": [], "updated": 0, "morocco_today": set(), "day": None}
lock = threading.Lock()


def guess_airport(p):
    """no destination in ads-b, so: below FL260, within 300 km, nose pointing roughly
    at the airport, and coming down (or already low). nearest one in time wins."""
    t, lat, lon, alt, gs, track, vrate = p
    if not isinstance(alt, (int, float)) or alt > 26000 or not gs or track is None:
        return None
    if alt > 12000 and (vrate or 0) > -300:
        return None
    best = None
    for code, ap in AIRPORTS.items():
        d = km(lat, lon, ap["lat"], ap["lon"])
        off = abs((bearing(lat, lon, ap["lat"], ap["lon"]) - track + 180) % 360 - 180)
        # close in, planes turn onto final from any side, so only demand the right direction far out
        if d > 300 or (d > 40 and off > 40):
            continue
        eta = d / (gs * 1.852)
        if best is None or eta < best[1]:
            best = (code, eta)
    return best and best[0]


def fetch_live():
    seen = {}
    for lat, lon, dist in AREAS:
        try:
            with urllib.request.urlopen(API.format(lat, lon, dist), timeout=15) as r:
                for ac in json.load(r).get("ac", []):
                    seen[ac["hex"]] = ac
        except Exception as e:
            print("poll failed:", e)
    return time.time(), seen


class Replay:
    """plays data/*-DAY.jsonl back as if it was the api, so the map works at 3am too
    and every screenshot can be reproduced"""
    SPEED = 10

    def __init__(self, start: str):
        day = start[:10]
        self.t0 = calendar.timegm(time.strptime(start, "%Y-%m-%dT%H:%M"))
        self.wall0 = time.time()
        self.tracks = {}
        # morocco first, then arrivals: the arrival tracks are denser, they win for the same plane
        for f in (f"data/morocco-{day}.jsonl", f"data/arrivals-{day}.jsonl"):
            for line in open(f):
                a = json.loads(line)
                pts = self.tracks.setdefault(a["icao"], {"meta": a, "pts": []})["pts"]
                pts += a["trace"]
        for tr in self.tracks.values():
            tr["pts"].sort(key=lambda p: p[0])
            tr["times"] = [p[0] for p in tr["pts"]]

    def __call__(self):
        now = self.t0 + (time.time() - self.wall0) * self.SPEED
        seen = {}
        for hx, tr in self.tracks.items():
            i = bisect.bisect_right(tr["times"], now) - 1
            if i < 0 or now - tr["times"][i] > 90:
                continue
            p, m = tr["pts"][i], tr["meta"]
            seen[hx] = {"hex": hx, "flight": m.get("flight"), "t": m.get("type"), "r": m.get("reg"), "lat": p[1], "lon": p[2],
                        "alt_baro": p[3], "gs": p[4], "track": p[5], "baro_rate": p[6], "seen_pos": now - p[0]}
        return now, seen


source = fetch_live


def poll_once():
    now, seen = source()
    out = []
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    for hx, ac in seen.items():
        if "lat" not in ac or not in_box(ac["lat"], ac["lon"], MAP_BOX):
            continue
        alt = ac.get("alt_baro")
        p = [now - (ac.get("seen_pos") or 0), ac["lat"], ac["lon"], alt, ac.get("gs"), ac.get("track"), ac.get("baro_rate")]
        h = history[hx]
        h.append(p)
        f = {"hex": hx, "flight": (ac.get("flight") or "").strip(), "type": ac.get("t"), "reg": ac.get("r"),
             "lat": p[1], "lon": p[2], "alt": alt, "gs": p[4], "track": p[5],
             "trail": [[q[1], q[2]] for q in h]}
        ap = guess_airport(p)
        if ap and model is not None:
            r = row(p, [q for q in h if p[0] - 120 <= q[0] < p[0]], ap, ac.get("t"))
            if r is not None:
                minutes = float(model.predict([r])[0])
                f.update(dest=ap, eta_min=round(max(minutes, 0), 1), eta_utc=time.strftime("%H:%M", time.gmtime(now + minutes * 60)))
        out.append(f)
        if in_box(p[1], p[2], MOROCCO):
            with lock:
                if state["day"] != day:
                    state["day"], state["morocco_today"] = day, set()
                state["morocco_today"].add(hx)
    for hx in list(history):
        if hx not in seen:
            del history[hx]
    with lock:
        state["flights"], state["updated"] = out, now


def poller():
    while True:
        poll_once()
        time.sleep(POLL)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory="web", **kw)

    def do_GET(self):
        if self.path.startswith("/api/flights"):
            with lock:
                body = json.dumps({"updated": state["updated"], "flights": state["flights"],
                                   "morocco_today": len(state["morocco_today"]),
                                   "airports": AIRPORTS}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if "--replay" in sys.argv:
        source = Replay(sys.argv[sys.argv.index("--replay") + 1])
        POLL = 1   # one real second = 10 replayed seconds, same as a live poll
    if model is None:
        print("no model.pkl, run train.py first. showing the map without predictions")
    threading.Thread(target=poller, daemon=True).start()
    port = int(os.environ.get("PORT", 8000))
    print(f"http://localhost:{port}")
    ThreadingHTTPServer(("", port), Handler).serve_forever()
