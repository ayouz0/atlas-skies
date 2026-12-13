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
