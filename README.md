# atlas skies

Live map of the sky over Morocco and the Canary Islands, and a model that predicts **when each
plane heading to the islands will touch down**, from nothing but its ADS-B position.

![map](docs/map.png)

> replay of 12 Dec 2026, 09:52 UTC: a day the model never saw during training.

## Use it

```sh
pip install -r requirements.txt
python server.py                            # live, http://localhost:8000
python server.py --replay 2026-12-12T09:40  # replay a downloaded day at 10x
```

Live data comes from [adsb.lol](https://adsb.lol), open ADS-B data, no API key.

## The data

ADS-B has no "destination" and no "landed at" field, just positions every few seconds.
`extract.py` streams a full day of adsb.lol's history (a ~3 GB tar on GitHub releases,
65-75k aircraft worldwide) without writing it to disk, and keeps:

- every **landing** at Gran Canaria, Tenerife South, Tenerife North, Lanzarote and
  Fuerteventura, with the 3 hours of track before touchdown
- every aircraft over **Morocco**, one point a minute, for the map

A landing = an airborne plane (it was above 3,000 ft) that then shows up on the ground or
below 300 ft over the field, within 6 km of the runway. Over the field, not above sea level:
Tenerife North sits at 2,076 ft, a plain "below 300 ft" rule never sees a plane land there.

```sh
python extract.py 2026.12.12   # ~10 min per day
```

3 days in `data/`: 682 landings. Island hoppers (Binter's ATRs) fly 5-6 legs a day, so a
track is cut at the last 5 minute gap before touchdown, that's the plane sitting at a gate,
otherwise "3 hours before landing" reaches back into the previous flight.

## The model

`features.py` turns a position plus the last 2 minutes into: distance to the runway, altitude,
ground speed, vertical rate and its 2 min average, how much it slowed down, how far the
nose points away from the airport (0 = straight in, 90+ = downwind or holding), hour of day,
airport and aircraft family. Target: minutes until touchdown. Gradient boosting with
absolute error loss, so a single holding pattern can't dominate.

The test set is **a whole day the model never saw**, not random points: random points from
the same flight on both sides would make it look a lot better than it is.

test day: `data/arrivals-2026-12-12.jsonl` (239 landings, 5600 samples), trained on 2 other day(s)

