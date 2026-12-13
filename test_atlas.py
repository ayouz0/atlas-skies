from extract import landings
from features import COLUMNS, row
from geo import AIRPORTS, km

ACE = AIRPORTS["GCRR"]
TFN = AIRPORTS["GCXO"]


def approach(ap, start_alt=8000, n=40):
    # straight in from the north-east, descending to the runway
    return [[i * 10, ap["lat"] + 0.3 * (1 - i / n), ap["lon"] + 0.3 * (1 - i / n), round(ap["elev"] + start_alt * (1 - i / n)), 160, 225, -800]
            for i in range(n + 1)]


def test_landing_found_at_sea_level_airport():
    assert [c for c, _ in landings(approach(ACE))] == ["GCRR"]


def test_landing_found_at_tenerife_north_2000ft_up():
    # a plain "below 300 ft" rule would never see tenerife north, it's at 2076 ft
    assert [c for c, _ in landings(approach(TFN))] == ["GCXO"]


def test_takeoff_is_not_a_landing():
    climb = list(reversed(approach(ACE)))
    assert list(landings(climb)) == []


def test_features():
    p = [0, ACE["lat"] + 0.5, ACE["lon"], 9000, 250, 180, -1000]
    r = dict(zip(COLUMNS, row(p, [], "GCRR", "B38M")))
    assert abs(r["dist_km"] - km(p[1], p[2], ACE["lat"], ACE["lon"])) < 1e-9
    assert r["off_track_deg"] < 1          # flying due south, the airport is due south
    assert r["family"] == 1                # a 737
    assert row([0, 28, -14, "ground", 0, 0, 0], [], "GCRR", None) is None
