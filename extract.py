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


def main(day):
    d = day.replace(".", "-")
    arr = open(f"data/arrivals-{d}.jsonl", "w")
    mor = open(f"data/morocco-{d}.jsonl", "w")
    seen = n_arr = n_mor = 0
    with tarfile.open(fileobj=Parts(parts(day)), mode="r|") as tar:
        for m in tar:
            if "trace_full" not in m.name or not m.isfile():
                continue
            seen += 1
            raw = tar.extractfile(m).read()
            try:
                t = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
            except Exception:
                continue
            base = t["timestamp"]
            pts = [[round(base + p[0], 1), p[1], p[2], p[3], p[4], p[5], p[7]] for p in t.get("trace") or []]
            info = next((p[8] for p in t.get("trace") or [] if isinstance(p[8], dict)), {}) or {}
            meta = {"icao": t.get("icao"), "type": t.get("t"), "reg": t.get("r"), "flight": (info.get("flight") or "").strip()}

            for code, i in landings(pts):
                touch = pts[i][0]
                track = [p for p in pts[:i + 1] if p[0] >= touch - LOOKBACK and p[1] is not None and p[3] != "ground"]
                if len(track) > 20:
                    arr.write(json.dumps({**meta, "airport": code, "touchdown": touch, "trace": track}) + "\n")
                    n_arr += 1

            over, last = [], 0
            for p in pts:
                if p[1] is not None and in_box(p[1], p[2], MOROCCO) and p[0] - last >= 60:
                    over.append(p)
                    last = p[0]
            if over:
                mor.write(json.dumps({**meta, "trace": over}) + "\n")
                n_mor += 1
            if seen % 20000 == 0:
                print(f"{day}: seen {seen}, {n_arr} canary landings, {n_mor} over morocco", file=sys.stderr, flush=True)
    print(f"{day}: done, seen {seen}, {n_arr} canary landings, {n_mor} over morocco", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
