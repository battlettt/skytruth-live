"""CLI entry point for SkyTruth Live."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .detector import analyze_window, haversine_km
from .export import render_dashboard_html, to_geojson
from .feeds import fetch_airplanes_live, load_readsb_json, simulate_ontario_corridor


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="skytruth", description="24/7 GNSS jamming and spoofing observatory")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sim = sub.add_parser("sim", help="Run reproducible Ontario corridor simulation")
    p_sim.add_argument("--seed", type=int, default=7)
    p_sim.add_argument("--clean", action="store_true", help="Run jammer-free control scenario")
    p_sim.add_argument("--notam", action="store_true", help="Attach a scheduled NAV CANADA NOTAM zone")
    p_sim.add_argument("--out-geojson", type=str, default="")
    p_sim.add_argument("--out-html", type=str, default="")

    p_live = sub.add_parser("live", help="Ingest local readsb JSON and/or live airplanes.live feed")
    p_live.add_argument("--readsb", type=str, default="", help="Path to /run/readsb/aircraft.json")
    p_live.add_argument("--lat", type=float, default=43.47)
    p_live.add_argument("--lon", type=float, default=-80.54)
    p_live.add_argument("--radius-nm", type=int, default=180)
    p_live.add_argument("--public-feed", action="store_true", help="Also poll public airplanes.live API")
    p_live.add_argument("--out-geojson", type=str, default="skytruth.geojson")
    p_live.add_argument("--out-html", type=str, default="skytruth.html")

    args = parser.parse_args(argv)

    if args.cmd == "sim":
        jammer = None if args.clean else (43.47, -80.54)
        obs, notams = simulate_ontario_corridor(seed=args.seed, jammer=jammer, include_notam=args.notam)
        snap = analyze_window(obs, notams=notams)
        print(
            f"SkyTruth sim (seed={args.seed}) | clear={snap.clear_cells} "
            f"jammed={snap.jammed_cells} (notam={snap.scheduled_notam_cells}, unannounced={snap.unannounced_jammed_cells}) "
            f"dropped_faulty={len(snap.dropped_faulty_icaos)}"
        )
        if jammer and snap.estimated_jammer_lat is not None and snap.estimated_jammer_lon is not None:
            err = haversine_km(jammer[0], jammer[1], snap.estimated_jammer_lat, snap.estimated_jammer_lon)
            print(f"Estimated jammer fix: ({snap.estimated_jammer_lat}, {snap.estimated_jammer_lon}) | error={err:.1f} km")
        if args.out_geojson:
            Path(args.out_geojson).write_text(json.dumps(to_geojson(snap), indent=2), encoding="utf-8")
        if args.out_html:
            Path(args.out_html).write_text(render_dashboard_html(snap), encoding="utf-8")
        return 0

    if args.cmd == "live":
        obs = []
        if args.readsb:
            obs.extend(load_readsb_json(args.readsb))
        if args.public_feed:
            obs.extend(fetch_airplanes_live(args.lat, args.lon, args.radius_nm))
        snap = analyze_window(obs)
        Path(args.out_geojson).write_text(json.dumps(to_geojson(snap), indent=2), encoding="utf-8")
        Path(args.out_html).write_text(render_dashboard_html(snap), encoding="utf-8")
        print(f"Wrote {args.out_geojson} and {args.out_html} from {len(obs)} aircraft observations")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
