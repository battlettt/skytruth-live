# SkyTruth Live (V1)

**24/7 real-world GNSS jamming and spoofing observatory fusing a local 1090 MHz ADS-B receiver, public ADS-B network feeds, chronic faulty-avionics suppression, and FAA/NAV CANADA NOTAM cross-checking.**

Zero external Python dependencies. Receive only.

## How It Works
1. **Local 1090 MHz Radio + Public Feeds (`skytruth/feeds.py`)**: Reads `/run/readsb/aircraft.json` from a window-mounted FlightAware Pro Stick Plus (or polls live `airplanes.live` regional feeds) for every aircraft's `NIC` and `NACp` GPS-integrity fields.
2. **Faulty-Avionics Learner (`skytruth/detector.py`)**: Learns ICAO tail numbers whose transponders chronically report low GPS quality across clean airspace and excludes them before voting.
3. **Beta-Binomial Cell Voting + Altitude Localization**: Gives each unique aircraft one vote per 0.25-degree cell, flags interference only at >= 95% posterior confidence, and weights lower-altitude degraded hits more heavily (tighter radio horizon) to place the ground jammer.
4. **NOTAM Cross-Check (`skytruth/detector.py`)**: Matches jammed cells against published FAA / NAV CANADA GPS testing NOTAM zones to separate scheduled exercises from unannounced anomalies.
5. **Open GeoJSON + Live HTML Observatory (`skytruth/export.py`)**: Writes GeoJSON and a self-contained interactive HTML map dashboard.

## Quick Start

```bash
# Run test suite
python3 -m unittest discover -s tests -v

# Run reproducible Ontario corridor simulation + write standalone HTML observatory
python3 -m skytruth.cli sim --seed 7 --notam --out-geojson skytruth.geojson --out-html skytruth.html

# Run against local readsb receiver + public airplanes.live feed
python3 -m skytruth.cli live --readsb /run/readsb/aircraft.json --public-feed --out-html skytruth.html
```

## Hardware & Build Manual
- Parts and reference designators: [docs/HARDWARE.md](docs/HARDWARE.md)
- Reproducible benchmark: [reports/BENCHMARK.md](reports/BENCHMARK.md)
- Lego-style step-by-step picture manual: included in `build-manuals` (`manuals/skytruth-live.json`, Set `ST-14`)
