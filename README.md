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

| distance to runway | samples | naive (distance / speed) | model |
|---|---|---|---|
| 0-25 km | 1165 | 2.1 min | **0.5 min** |
| 25-50 km | 742 | 5.5 min | **1.0 min** |
| 50-100 km | 807 | 7.2 min | **1.3 min** |
| 100-200 km | 1223 | 8.4 min | **1.4 min** |
| 200-400 km | 1663 | 10.2 min | **1.6 min** |
| all | 5600 | 7.1 min | **1.2 min** |

median error of the model: 0.8 min, 90% of predictions within 2.9 min

| airport | landings in test day | model error |
|---|---|---|
| Gran Canaria (GCLP) | 1 | 2.0 min |
| Tenerife North (GCXO) | 92 | 1.3 min |
| Lanzarote (GCRR) | 114 | 1.1 min |
| Fuerteventura (GCFV) | 32 | 1.4 min |

The baseline is "distance divided by ground speed". It's off by 10 minutes from 300 km out
because planes don't fly straight at the runway: they slow down, follow arrival routes and
turn onto final. The model learns those for each airport.

![error](docs/error.png)

## Honest limits

- **Coverage.** adsb.lol is fed by volunteers' receivers. Lanzarote, Fuerteventura and Tenerife
  North are seen down to the runway. Gran Canaria and Tenerife South are mostly not seen low
  enough to detect the landing, so they barely exist in the training data. Over Morocco there's
  no low coverage at all, that's why the predictions are for the islands and not for Casablanca.
- **Destination is a guess.** Live, a plane gets a prediction when it's below FL260, coming down,
  within 300 km and pointing at an island airport (`server.py`, `guess_airport`).
- **3 days of data.** Good enough to beat the naive answer by 6x. Not enough for seasons,
  weather or the summer schedule.

## Layout

```
extract.py   stream a day of adsb.lol history, keep canary landings + morocco traffic
geo.py       airports, distances, bearings
features.py  shared by training and the live server, so they can't drift apart
train.py     training + evaluation on a held-out day, writes docs/
server.py    live (or replayed) map + predictions, stdlib only
web/         the map, plain svg, no map library
```

Map outlines: Natural Earth (public domain). Flight data: adsb.lol (ODbL).
