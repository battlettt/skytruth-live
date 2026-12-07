"""GeoJSON and standalone HTML observatory dashboard exporters."""
from __future__ import annotations

import json
from typing import Any, Dict

from .detector import ObservatorySnapshot


def to_geojson(snap: ObservatorySnapshot, cell_deg: float = 0.25) -> Dict[str, Any]:
    half = cell_deg / 2.0
    features = []
    for c in snap.cells:
        if c.status == "insufficient":
            continue
        ring = [
            [round(c.lon - half, 4), round(c.lat - half, 4)],
            [round(c.lon + half, 4), round(c.lat - half, 4)],
            [round(c.lon + half, 4), round(c.lat + half, 4)],
            [round(c.lon - half, 4), round(c.lat + half, 4)],
            [round(c.lon - half, 4), round(c.lat - half, 4)],
        ]
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [ring]},
                "properties": {
                    "cell_id": c.cell_id,
                    "status": c.status,
                    "total_aircraft": c.total_aircraft,
                    "degraded_aircraft": c.degraded_aircraft,
                    "posterior_mean": c.posterior_mean,
                    "notam_match": c.notam_match,
                    "notam_authority": c.notam_authority,
                },
            }
        )
    if snap.estimated_jammer_lat is not None and snap.estimated_jammer_lon is not None:
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [snap.estimated_jammer_lon, snap.estimated_jammer_lat],
                },
                "properties": {
                    "kind": "estimated_jammer",
                    "jammed_cells": snap.jammed_cells,
                    "unannounced_jammed_cells": snap.unannounced_jammed_cells,
                },
            }
        )
    return {
        "type": "FeatureCollection",
        "properties": {
            "jammed_cells": snap.jammed_cells,
            "clear_cells": snap.clear_cells,
            "scheduled_notam_cells": snap.scheduled_notam_cells,
            "unannounced_jammed_cells": snap.unannounced_jammed_cells,
            "dropped_faulty_icaos": snap.dropped_faulty_icaos,
        },
        "features": features,
    }


def render_dashboard_html(snap: ObservatorySnapshot, title: str = "SkyTruth Live Observatory") -> str:
    geo = json.dumps(to_geojson(snap)).replace("</", "<\\/")
    fix_str = (
        f"{snap.estimated_jammer_lat:.3f}, {snap.estimated_jammer_lon:.3f}"
        if snap.estimated_jammer_lat is not None
        else "None detected"
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
  :root{{--bg:#0d131a;--card:#141d26;--ink:#e7eff6;--dim:#8fa2b5;--line:#253342;--ok:#3fb975;--warn:#f2b84b;--bad:#ef5350}}
  *{{box-sizing:border-box}} body{{margin:0;padding:24px;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
  .wrap{{max-width:1040px;margin:0 auto}} h1{{margin:0 0 6px;font-size:26px}} p.sub{{margin:0 0 18px;color:var(--dim)}}
  .kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:18px}}
  .kpi{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}}
  .kpi b{{display:block;font:700 22px ui-monospace,monospace}} .kpi span{{font-size:12px;color:var(--dim)}}
  .stage{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}}
  canvas{{display:block;width:100%;height:420px;background:#0a0f14;border-radius:8px}}
  .leg{{display:flex;flex-wrap:wrap;gap:14px;margin-top:12px;font:12px ui-monospace,monospace;color:var(--dim)}}
  .leg i{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}}
</style>
</head>
<body>
<div class="wrap">
  <h1>{title}</h1>
  <p class="sub">1090 MHz ADS-B GNSS integrity observatory with Beta-binomial filtering, chronic faulty-avionics suppression, and FAA/NAV CANADA NOTAM cross-checking.</p>
  <div class="kpis">
    <div class="kpi"><b>{snap.clear_cells}</b><span>Clear cells</span></div>
    <div class="kpi"><b style="color:var(--bad)">{snap.unannounced_jammed_cells}</b><span>Unannounced jammed cells</span></div>
    <div class="kpi"><b style="color:var(--warn)">{snap.scheduled_notam_cells}</b><span>Scheduled NOTAM cells</span></div>
    <div class="kpi"><b>{len(snap.dropped_faulty_icaos)}</b><span>Chronic bad transponders dropped</span></div>
    <div class="kpi"><b>{fix_str}</b><span>Estimated jammer fix</span></div>
  </div>
  <div class="stage">
    <canvas id="map" width="960" height="420"></canvas>
    <div class="leg">
      <span><i style="background:#2b8cbe"></i>Clear airspace</span>
      <span><i style="background:#ef5350"></i>Unannounced GPS jamming</span>
      <span><i style="background:#f2b84b"></i>Scheduled NOTAM GPS test</span>
      <span><i style="background:#ffffff"></i>Estimated ground jammer fix</span>
    </div>
  </div>
</div>
<script>
const GEO = {geo};
const cv = document.getElementById('map'), ctx = cv.getContext('2d');
const polys = GEO.features.filter(f => f.geometry.type === 'Polygon');
const pts = GEO.features.filter(f => f.geometry.type === 'Point');
let minLon = 180, maxLon = -180, minLat = 90, maxLat = -90;
polys.forEach(f => f.geometry.coordinates[0].forEach(([x,y]) => {{
  minLon = Math.min(minLon, x); maxLon = Math.max(maxLon, x);
  minLat = Math.min(minLat, y); maxLat = Math.max(maxLat, y);
}}));
const pad = 30, W = cv.width, H = cv.height;
const sx = x => pad + ((x - minLon) / Math.max(0.01, maxLon - minLon)) * (W - pad * 2);
const sy = y => H - pad - ((y - minLat) / Math.max(0.01, maxLat - minLat)) * (H - pad * 2);
polys.forEach(f => {{
  const p = f.properties;
  ctx.fillStyle = p.status === 'clear' ? 'rgba(43,140,190,0.45)' : (p.notam_match ? 'rgba(242,184,75,0.75)' : 'rgba(239,83,80,0.78)');
  ctx.strokeStyle = 'rgba(255,255,255,0.12)';
  ctx.beginPath();
  f.geometry.coordinates[0].forEach(([x,y], i) => i ? ctx.lineTo(sx(x), sy(y)) : ctx.moveTo(sx(x), sy(y)));
  ctx.closePath(); ctx.fill(); ctx.stroke();
}});
pts.forEach(f => {{
  const [x,y] = f.geometry.coordinates;
  ctx.fillStyle = '#ffffff'; ctx.beginPath(); ctx.arc(sx(x), sy(y), 6, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = '#ef5350'; ctx.lineWidth = 2; ctx.stroke();
}});
</script>
</body>
</html>
"""
