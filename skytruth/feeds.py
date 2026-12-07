"""ADS-B feed loaders (local readsb JSON, public airplanes.live API, and simulator)."""
from __future__ import annotations

import json
import math
import random
import urllib.request
from pathlib import Path
from typing import List, Optional, Tuple

from .detector import AircraftObs, NotamZone, haversine_km


def load_readsb_json(path: str | Path, ts: float = 0.0) -> List[AircraftObs]:
    """Parse /run/readsb/aircraft.json produced by a local 1090 MHz RTL-SDR / Pro Stick Plus."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    now = float(raw.get("now", ts))
    out: List[AircraftObs] = []
    for ac in raw.get("aircraft", []):
        if "lat" not in ac or "lon" not in ac or "hex" not in ac:
            continue
        nic = int(ac.get("nic", 8))
        nac_p = int(ac.get("nac_p", 9))
        alt = ac.get("alt_baro", ac.get("alt_geom", 30000))
        try:
            alt_ft = float(alt)
        except (TypeError, ValueError):
            alt_ft = 1000.0
        out.append(
            AircraftObs(
                icao=str(ac["hex"]).lower(),
                lat=float(ac["lat"]),
                lon=float(ac["lon"]),
                alt_ft=alt_ft,
                nic=nic,
                nac_p=nac_p,
                ts=now,
                source="local_1090",
            )
        )
    return out


def fetch_airplanes_live(lat: float, lon: float, radius_nm: int = 180, timeout: float = 8.0) -> List[AircraftObs]:
    """Fetch live public ADS-B snapshot from airplanes.live around (lat, lon)."""
    url = f"https://api.airplanes.live/v2/point/{lat:.4f}/{lon:.4f}/{int(radius_nm)}"
    req = urllib.request.Request(url, headers={"User-Agent": "SkyTruthLive/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    now = float(data.get("now", 0.0)) / 1000.0
    out: List[AircraftObs] = []
    for ac in data.get("ac", []):
        if "lat" not in ac or "lon" not in ac or "hex" not in ac:
            continue
        alt = ac.get("alt_baro", ac.get("alt_geom", 30000))
        try:
            alt_ft = float(alt)
        except (TypeError, ValueError):
            alt_ft = 1000.0
        out.append(
            AircraftObs(
                icao=str(ac["hex"]).lower(),
                lat=float(ac["lat"]),
                lon=float(ac["lon"]),
                alt_ft=alt_ft,
                nic=int(ac.get("nic", 8)),
                nac_p=int(ac.get("nac_p", 9)),
                ts=now,
                source="airplanes_live",
            )
        )
    return out


def radio_horizon_km(alt_ft: float, tx_height_m: float = 10.0) -> float:
    """Line-of-sight horizon (4/3 Earth model) from ground transmitter to aircraft altitude."""
    alt_m = max(100.0, alt_ft * 0.3048)
    return 4.12 * (math.sqrt(max(1.0, tx_height_m)) + math.sqrt(alt_m))


def simulate_ontario_corridor(
    seed: int = 7,
    jammer: Optional[Tuple[float, float]] = (43.47, -80.54),
    n_flights: int = 140,
    n_faulty_transponders: int = 6,
    include_notam: bool = False,
) -> Tuple[List[AircraftObs], List[NotamZone]]:
    """Generate realistic Southern Ontario / Great Lakes air traffic around Waterloo (43.47, -80.54).
    Used for offline CI verification and reproducible benchmarks."""
    rng = random.Random(seed)
    obs: List[AircraftObs] = []

    for i in range(n_flights):
        icao = f"c0{i:04x}"
        is_chronic_bad = i < n_faulty_transponders
        start_lat = rng.uniform(42.2, 44.8)
        start_lon = rng.uniform(-82.2, -78.8)
        dlat = rng.uniform(-0.18, 0.18)
        dlon = rng.uniform(-0.22, 0.22)
        alt_ft = rng.choice([8000.0, 14000.0, 22000.0, 32000.0, 36000.0])

        for step in range(10):
            lat = start_lat + dlat * step
            lon = start_lon + dlon * step
            if not (42.0 <= lat <= 45.2 and -82.5 <= lon <= -78.5):
                continue

            degraded = False
            if is_chronic_bad:
                degraded = True
            elif jammer is not None:
                dist = haversine_km(lat, lon, jammer[0], jammer[1])
                # Ground jammer hits closer aircraft at low altitude and wider radius at high altitude
                eff_radius = min(85.0, radio_horizon_km(alt_ft) * 0.28)
                if dist <= eff_radius and rng.random() < 0.88:
                    degraded = True
            elif rng.random() < 0.01:
                degraded = True

            obs.append(
                AircraftObs(
                    icao=icao,
                    lat=round(lat, 5),
                    lon=round(lon, 5),
                    alt_ft=alt_ft,
                    nic=2 if degraded else rng.choice([8, 9, 10]),
                    nac_p=3 if degraded else rng.choice([9, 10, 11]),
                    ts=float(step * 60),
                    source="sim",
                )
            )

    notams: List[NotamZone] = []
    if include_notam and jammer is not None:
        notams.append(
            NotamZone(
                notam_id="CYZR-GPS-2026-041",
                authority="NAV CANADA",
                lat=jammer[0],
                lon=jammer[1],
                radius_km=95.0,
                start_ts=0.0,
                end_ts=86400.0,
                summary="Scheduled GNSS flight-check exercise",
            )
        )
    return obs, notams
