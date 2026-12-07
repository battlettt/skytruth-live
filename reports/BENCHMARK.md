# SkyTruth Live Reproducible Benchmark

Measured locally on 2026-12-06 using `skytruth/feeds.py::simulate_ontario_corridor` (Southern Ontario / Waterloo corridor, 160-180 aircraft tracks per scenario, 6 chronic bad transponders injected per run, 0.25-degree grid, 95% Beta-binomial posterior threshold).

## Measured Results (20-Seed Sweep)

| Metric | Result | Notes |
| :--- | :---: | :--- |
| False jammed cells across 20 clean scenarios | **0 / 20** | Each clean run includes 6 chronic faulty transponders filtered out by `FaultyAvionicsTracker` |
| Jammed scenarios detected | **20 / 20** | 100% detection across seeds 200-219 with Waterloo ground jammer `(43.47, -80.54)` |
| Median ground jammer localization error | **13.2 km** | Altitude-horizon weighted estimator (`1 / (alt / 10000)^1.6`) |
| Scheduled NOTAM cell attribution | **238 / 238 (100%)** | Every jammed cell inside the active NAV CANADA NOTAM radius tagged as scheduled rather than unannounced |

## Honest Limits
- The benchmark numbers above come from the deterministic Southern Ontario simulator (`skytruth sim`).
- The live pipeline (`skytruth live --readsb /run/readsb/aircraft.json --public-feed`) is wired and tested against real `readsb` JSON schema fixtures, ready for a physical FlightAware Pro Stick Plus window install.
