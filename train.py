# trains the arrival time model on data/arrivals-*.jsonl and writes:
#   model.pkl           the model the live server uses
#   docs/results.md     the numbers
#   docs/error.png      error by distance, model vs the naive answer
#
# the test set is a whole DAY the model never saw, not random points: random points from
# the same flight in train and test would make the score look way better than it is.
import glob
import json
import pickle
import sys
from bisect import bisect_left

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from features import CATEGORICAL, COLUMNS, row
from geo import AIRPORTS

MAX_KM = 400
GAP_S = 300         # no position for 5 minutes = it was on the ground (or out of coverage)
STEP_S = 60          # one sample per minute of each approach, more is the same info again
BUCKETS = [(0, 25), (25, 50), (50, 100), (100, 200), (200, 400)]


def samples(path):
    X, y, flight = [], [], []
    for line in open(path):
        a = json.loads(line)
        pts, touch = a["trace"], a["touchdown"]
        # inter-island planes fly 5-6 legs a day, and 3 hours back can reach the previous leg.
        # ground points aren't kept, so sitting at the gate shows up as a gap: cut there
        for k in range(len(pts) - 1, 0, -1):
            if pts[k][0] - pts[k - 1][0] > GAP_S:
                pts = pts[k:]
                break
        times = [p[0] for p in pts]
        last = 0
        for i, p in enumerate(pts):
            if p[0] - last < STEP_S:
                continue
            hist = pts[bisect_left(times, p[0] - 120):i]
            r = row(p, hist, a["airport"], a["type"])
            if r is None or r[0] > MAX_KM:
                continue
            last = p[0]
            X.append(r)
            y.append((touch - p[0]) / 60)
            flight.append(f'{a["icao"]}-{touch}')
    return X, y, flight


def mae_by_bucket(dist, err):
    out = []
    for lo, hi in BUCKETS:
        m = (dist >= lo) & (dist < hi)
        out.append((f"{lo}-{hi} km", int(m.sum()), float(np.abs(err[m]).mean()) if m.any() else float("nan")))
    return out


