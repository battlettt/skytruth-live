import json
import tempfile
import unittest
from pathlib import Path

from skytruth.detector import AircraftObs, FaultyAvionicsTracker, analyze_window, haversine_km
from skytruth.export import render_dashboard_html, to_geojson
from skytruth.feeds import load_readsb_json, simulate_ontario_corridor


class SkyTruthTests(unittest.TestCase):
    def test_clean_corridor_has_zero_false_jammed_cells_despite_faulty_transponders(self):
        obs, notams = simulate_ontario_corridor(seed=11, jammer=None, n_flights=160, n_faulty_transponders=8)
        snap = analyze_window(obs, notams=notams)
        self.assertEqual(snap.jammed_cells, 0)
        self.assertGreater(snap.clear_cells, 20)
        self.assertGreaterEqual(len(snap.dropped_faulty_icaos), 5)

    def test_jammed_corridor_detected_and_localized(self):
        true_lat, true_lon = 43.47, -80.54
        obs, notams = simulate_ontario_corridor(seed=7, jammer=(true_lat, true_lon), n_flights=180)
        snap = analyze_window(obs, notams=notams)
        self.assertGreater(snap.jammed_cells, 4)
        self.assertEqual(snap.scheduled_notam_cells, 0)
        self.assertEqual(snap.unannounced_jammed_cells, snap.jammed_cells)
        self.assertIsNotNone(snap.estimated_jammer_lat)
        err_km = haversine_km(true_lat, true_lon, snap.estimated_jammer_lat, snap.estimated_jammer_lon)
        self.assertLess(err_km, 25.0)

    def test_notam_cross_check_separates_scheduled_tests(self):
        obs, notams = simulate_ontario_corridor(seed=7, jammer=(43.47, -80.54), n_flights=180, include_notam=True)
        snap = analyze_window(obs, notams=notams)
        self.assertGreater(snap.scheduled_notam_cells, 0)
        self.assertEqual(snap.unannounced_jammed_cells, 0)

    def test_faulty_avionics_tracker_flags_chronic_bad_tail(self):
        tracker = FaultyAvionicsTracker(min_cells=4, bad_ratio_threshold=0.85)
        bad_obs = [
            AircraftObs(icao="bad001", lat=43.0 + i * 0.3, lon=-80.5, alt_ft=32000, nic=1, nac_p=2)
            for i in range(6)
        ]
        good_obs = [
            AircraftObs(icao="ok0001", lat=43.0 + i * 0.3, lon=-80.5, alt_ft=32000, nic=9, nac_p=10)
            for i in range(6)
        ]
        tracker.update(bad_obs + good_obs)
        faulty = tracker.faulty_icaos()
        self.assertIn("bad001", faulty)
        self.assertNotIn("ok0001", faulty)

    def test_readsb_loader_and_exporters(self):
        sample = {
            "now": 1733500000.0,
            "aircraft": [
                {"hex": "c07b2a", "lat": 43.47, "lon": -80.54, "alt_baro": 34000, "nic": 9, "nac_p": 10},
                {"hex": "a1b2c3", "lat": 43.48, "lon": -80.53, "alt_baro": 18000, "nic": 2, "nac_p": 3},
                {"hex": "no_pos", "alt_baro": 10000},
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "aircraft.json"
            p.write_text(json.dumps(sample), encoding="utf-8")
            loaded = load_readsb_json(p)
            self.assertEqual(len(loaded), 2)

        obs, notams = simulate_ontario_corridor(seed=7, jammer=(43.47, -80.54), include_notam=True)
        snap = analyze_window(obs, notams=notams)
        geo = to_geojson(snap)
        self.assertEqual(geo["type"], "FeatureCollection")
        self.assertGreater(len(geo["features"]), 10)
        html = render_dashboard_html(snap)
        self.assertIn("SkyTruth Live Observatory", html)
        self.assertIn("CYZR-GPS-2026-041", html)


if __name__ == "__main__":
    unittest.main()
