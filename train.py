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
        # inter-island planes fly several legs a day, and 3 hours back can reach the previous leg.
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


def main():
    files = sorted(glob.glob("data/arrivals-*.jsonl"))
    if len(files) < 2:
        sys.exit("need at least 2 days of data/arrivals-*.jsonl, run extract.py first")
    test_file, train_files = files[-1], files[:-1]

    Xtr, ytr = [], []
    for f in train_files:
        X, y, _ = samples(f)
        Xtr += X
        ytr += y
    Xte, yte, fte = samples(test_file)
    Xtr, ytr, Xte, yte = map(np.array, (Xtr, ytr, Xte, yte))
    print(f"train: {len(Xtr)} samples from {', '.join(train_files)}")
    print(f"test:  {len(Xte)} samples, {len(set(fte))} landings from {test_file}")

    model = HistGradientBoostingRegressor(
        loss="absolute_error",         # minutes off, not squared minutes: one holding pattern shouldn't dominate
        max_iter=600, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=40,
        categorical_features=CATEGORICAL, random_state=0)
    model.fit(Xtr, ytr)

    pred = model.predict(Xte)
    naive = Xte[:, COLUMNS.index("naive_min")]
    dist = Xte[:, COLUMNS.index("dist_km")]
    m_err, n_err = pred - yte, naive - yte
    rows_m, rows_n = mae_by_bucket(dist, m_err), mae_by_bucket(dist, n_err)

    lines = [
        f"test day: `{test_file}` ({len(set(fte))} landings, {len(Xte)} samples), trained on {len(train_files)} other day(s)\n",
        "| distance to runway | samples | naive (distance / speed) | model |",
        "|---|---|---|---|",
    ]
    for (b, n, mn), (_, _, nn) in zip(rows_m, rows_n):
        lines.append(f"| {b} | {n} | {nn:.1f} min | **{mn:.1f} min** |")
    lines.append(f"| all | {len(Xte)} | {np.abs(n_err).mean():.1f} min | **{np.abs(m_err).mean():.1f} min** |")
    lines.append(f"\nmedian error of the model: {np.median(np.abs(m_err)):.1f} min, "
                 f"90% of predictions within {np.percentile(np.abs(m_err), 90):.1f} min")
    per_ap = []
    ap_col = Xte[:, COLUMNS.index("airport")].astype(int)
    for i, code in enumerate(AIRPORTS):
        m = ap_col == i
        if m.any():
            per_ap.append(f"| {AIRPORTS[code]['name']} ({code}) | {len(set(np.array(fte)[m]))} | {np.abs(m_err[m]).mean():.1f} min |")
    lines += ["\n| airport | landings in test day | model error |", "|---|---|---|", *per_ap]
    report = "\n".join(lines)
    print(report)
    open("docs/results.md", "w").write(report + "\n")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = [b for b, *_ in rows_m]
    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=160)
    ax.bar(x - 0.2, [r[2] for r in rows_n], 0.4, label="distance / speed", color="#c9bfb3")
    ax.bar(x + 0.2, [r[2] for r in rows_m], 0.4, label="model", color="#c2562f")
    ax.set_xticks(x, labels)
    ax.set_ylabel("mean error (minutes)")
    ax.set_title("how wrong the landing time is, by distance to the runway")
    ax.legend(frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig("docs/error.png")

    pickle.dump(model, open("model.pkl", "wb"))
    print("wrote model.pkl, docs/results.md, docs/error.png")


if __name__ == "__main__":
    main()
