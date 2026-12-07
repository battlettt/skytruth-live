"""Core GNSS interference detector, faulty-avionics learner, and NOTAM correlator."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class AircraftObs:
    """Single ADS-B aircraft observation carrying GNSS quality fields."""
    icao: str
    lat: float
    lon: float
    alt_ft: float
    nic: int
    nac_p: int
    ts: float = 0.0
    source: str = "local_1090"


@dataclass(frozen=True)
class NotamZone:
    """Published FAA or NAV CANADA GPS testing NOTAM circle."""
    notam_id: str
    authority: str
    lat: float
    lon: float
    radius_km: float
    start_ts: float
    end_ts: float
    summary: str = ""


@dataclass
class CellResult:
    cell_id: str
    lat: float
    lon: float
    total_aircraft: int
    degraded_aircraft: int
    posterior_mean: float
    status: str  # "clear", "jammed", "insufficient"
    notam_match: Optional[str] = None
    notam_authority: Optional[str] = None


@dataclass
class ObservatorySnapshot:
    cells: List[CellResult]
    jammed_cells: int
    clear_cells: int
    dropped_faulty_icaos: List[str]
    estimated_jammer_lat: Optional[float]
    estimated_jammer_lon: Optional[float]
    scheduled_notam_cells: int
    unannounced_jammed_cells: int


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


class FaultyAvionicsTracker:
    """Learns aircraft whose transponders chronically report low NIC/NACp even in clean airspace."""

    def __init__(self, min_cells: int = 4, bad_ratio_threshold: float = 0.85) -> None:
        self.min_cells = min_cells
        self.bad_ratio_threshold = bad_ratio_threshold
        self._history: Dict[str, Dict[str, Tuple[int, int]]] = {}  # icao -> cell -> (bad, total)

    def update(self, obs_list: Iterable[AircraftObs], cell_deg: float = 0.25) -> None:
        for o in obs_list:
            cid = cell_key(o.lat, o.lon, cell_deg)[0]
            bad = 1 if is_degraded(o) else 0
            cells = self._history.setdefault(o.icao, {})
            b, t = cells.get(cid, (0, 0))
            cells[cid] = (b + bad, t + 1)

    def faulty_icaos(self) -> set[str]:
        out: set[str] = set()
        for icao, cells in self._history.items():
            if len(cells) < self.min_cells:
                continue
            bad_cells = sum(1 for b, t in cells.values() if t > 0 and (b / t) >= 0.75)
            if (bad_cells / len(cells)) >= self.bad_ratio_threshold:
                out.add(icao)
        return out


def is_degraded(obs: AircraftObs) -> bool:
    """NIC < 7 or NACp < 8 indicates degraded GNSS integrity on modern ADS-B avionics."""
    return obs.nic < 7 or obs.nac_p < 8


def cell_key(lat: float, lon: float, cell_deg: float = 0.25) -> Tuple[str, float, float]:
    r = math.floor(lat / cell_deg)
    c = math.floor(lon / cell_deg)
    clat = (r + 0.5) * cell_deg
    clon = (c + 0.5) * cell_deg
    return f"{r}:{c}", round(clat, 4), round(clon, 4)


def _beta_tail_prob(k: int, n: int, p0: float = 0.15, alpha0: float = 1.0, beta0: float = 19.0) -> float:
    """Compute P(theta > p0 | k degraded of n) under Beta(alpha0 + k, beta0 + n - k) via Simpson integration."""
    a = alpha0 + k
    b = beta0 + (n - k)
    steps = 80
    # Compute unnormalized Beta density on [0, 1] using log-gamma stability
    log_norm = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)

    def pdf(x: float) -> float:
        if x <= 0.0 or x >= 1.0:
            return 0.0
        return math.exp((a - 1.0) * math.log(x) + (b - 1.0) * math.log(1.0 - x) - log_norm)

    lo, hi = p0, 1.0
    h = (hi - lo) / steps
    acc = pdf(lo) + pdf(hi)
    for i in range(1, steps):
        x = lo + i * h
        acc += (4.0 if i % 2 == 1 else 2.0) * pdf(x)
    return max(0.0, min(1.0, acc * h / 3.0))


def analyze_window(
    observations: Iterable[AircraftObs],
    notams: Optional[List[NotamZone]] = None,
    tracker: Optional[FaultyAvionicsTracker] = None,
    cell_deg: float = 0.25,
    min_aircraft: int = 4,
    confidence_threshold: float = 0.95,
) -> ObservatorySnapshot:
    """Aggregate one vote per aircraft per map cell, filter chronic bad avionics,
    test Beta-binomial confidence, localize jammer, and cross-check NOTAMs."""
    obs_list = list(observations)
    if tracker is None:
        tracker = FaultyAvionicsTracker()
    tracker.update(obs_list, cell_deg=cell_deg)
    faulty = tracker.faulty_icaos()

    # One vote per unique aircraft per cell
    per_cell: Dict[str, Dict[str, List[int]]] = {}
    coords: Dict[str, Tuple[float, float]] = {}
    degraded_points: List[Tuple[float, float, float]] = []

    for o in obs_list:
        if o.icao in faulty:
            continue
        cid, clat, clon = cell_key(o.lat, o.lon, cell_deg)
        coords[cid] = (clat, clon)
        votes = per_cell.setdefault(cid, {}).setdefault(o.icao, [0, 0])
        votes[1] += 1
        if is_degraded(o):
            votes[0] += 1
            degraded_points.append((o.lat, o.lon, max(1000.0, o.alt_ft)))

    cells: List[CellResult] = []
    notams = notams or []
    scheduled = 0
    unannounced = 0

    for cid, aircraft_map in sorted(per_cell.items()):
        clat, clon = coords[cid]
        total = len(aircraft_map)
        degraded = sum(1 for b, t in aircraft_map.values() if t > 0 and (b / t) >= 0.5)
        post_mean = (1.0 + degraded) / (20.0 + total)

        if total < min_aircraft:
            status = "insufficient"
        else:
            p_jam = _beta_tail_prob(degraded, total, p0=0.15)
            status = "jammed" if p_jam >= confidence_threshold else "clear"

        matched_id = None
        matched_auth = None
        if status == "jammed":
            for nz in notams:
                if haversine_km(clat, clon, nz.lat, nz.lon) <= nz.radius_km:
                    matched_id = nz.notam_id
                    matched_auth = nz.authority
                    break
            if matched_id:
                scheduled += 1
            else:
                unannounced += 1

        cells.append(
            CellResult(
                cell_id=cid,
                lat=clat,
                lon=clon,
                total_aircraft=total,
                degraded_aircraft=degraded,
                posterior_mean=round(post_mean, 4),
                status=status,
                notam_match=matched_id,
                notam_authority=matched_auth,
            )
        )

    # Altitude-weighted localization: lower-altitude degraded hits carry much tighter
    # radio-horizon geometry (weight ~ 1 / alt_ft^1.5), pulling the fix close to the ground jammer.
    est_lat, est_lon = None, None
    jammed_list = [c for c in cells if c.status == "jammed"]
    if jammed_list and degraded_points:
        jammed_ids = {c.cell_id for c in jammed_list}
        weighted = [
            (lat, lon, 1.0 / ((alt / 10000.0) ** 1.6))
            for lat, lon, alt in degraded_points
            if cell_key(lat, lon, cell_deg)[0] in jammed_ids
        ]
        if weighted:
            wsum = sum(w for _, _, w in weighted)
            est_lat = round(sum(lat * w for lat, _, w in weighted) / wsum, 4)
            est_lon = round(sum(lon * w for _, lon, w in weighted) / wsum, 4)

    return ObservatorySnapshot(
        cells=cells,
        jammed_cells=len(jammed_list),
        clear_cells=sum(1 for c in cells if c.status == "clear"),
        dropped_faulty_icaos=sorted(faulty),
        estimated_jammer_lat=est_lat,
        estimated_jammer_lon=est_lon,
        scheduled_notam_cells=scheduled,
        unannounced_jammed_cells=unannounced,
    )
