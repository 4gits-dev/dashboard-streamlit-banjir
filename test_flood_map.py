import unittest
from pathlib import Path
import pandas as pd
import folium
from flood_map import (
    parse_coordinate, prepare_events, load_events, filter_events,
    build_event_map, build_simulation_map, map_counts, DIRECT, APPROX, MISSING, event_popup,
)

BASE = Path(__file__).resolve().parent


class FloodMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spatial = pd.read_csv(BASE / "data_spasial_lengkap.csv")
        cls.raw = pd.read_csv(BASE / "rekap_banjir_bersih_2017_2026.csv")
        cls.events = load_events(BASE, cls.spatial)

    def test_decimal_and_dms_coordinates(self):
        self.assertAlmostEqual(parse_coordinate('6°59\'15.77"S', "lat"), -6.9877138889)
        self.assertAlmostEqual(parse_coordinate('107°37\'7.29"E', "lon"), 107.6186916667)
        for value in ("abc", "nan", "inf", "6°90\'1S", 910):
            self.assertTrue(pd.isna(parse_coordinate(value, "lat")))
        self.assertTrue(pd.isna(parse_coordinate('6°59\'15.77"E', "lat")))

    def test_screenshot_date_has_three_events_not_reference_villages(self):
        day = filter_events(self.events, "2021-11-10", "2021-11-10")
        self.assertEqual(set(day.desa), {"Rancamalang", "Panyadap", "Cigadung"})
        self.assertEqual(map_counts(day), {"total": 3, "direct": 2, "approx": 1, "missing": 0})
        m, _ = build_event_map(day, self.spatial)
        cluster = next(c for c in m._children.values() if c.__class__.__name__ == "MarkerCluster")
        markers = [x for x in cluster._children.values() if isinstance(x, folium.Marker)]
        self.assertEqual(len(markers), 3)
        rendered = m.get_root().render()
        for text in ("Rancamalang", "Panyadap", "Cigadung", "10-11-2021", "GeoNames", "fitBounds"):
            self.assertIn(text, rendered)

    def test_all_records_preserved_and_all_dates_selectable(self):
        self.assertEqual(len(self.events), len(self.raw))
        self.assertEqual(self.events.no.tolist(), self.raw.no.tolist())
        self.assertEqual(self.events.tanggal_banjir.nunique(), 120)
        self.assertEqual(map_counts(self.events), {"total": 284, "direct": 167, "approx": 67, "missing": 50})
        self.assertEqual(len(filter_events(self.events, "2026-04-14", "2026-04-14")), 1)
        self.assertEqual(len(filter_events(self.events, "2017-01-01", "2017-01-01")), 0)
        original_with_coords = self.raw.lat.notna()
        self.assertTrue(self.events.loc[original_with_coords, "status_koordinat"].eq(DIRECT).all())

    def test_same_village_different_district_never_forced(self):
        a = self.raw.iloc[0].copy()
        a["desa"] = "Bojongsoang"; a["kecamatan"] = "Kecamatan lain"
        a["lat"] = a["lon"] = None
        result = prepare_events(pd.DataFrame([a]), self.spatial)
        self.assertEqual(result.iloc[0].status_koordinat, MISSING)
        a["kecamatan"] = "Bojongsoang"
        result = prepare_events(pd.DataFrame([a]), self.spatial)
        self.assertEqual(result.iloc[0].status_koordinat, APPROX)

    def test_same_point_multiple_events_not_dropped(self):
        day = filter_events(self.events, "2021-11-10", "2021-11-10")
        both = pd.concat([day.iloc[[0]], day.iloc[[0]]], ignore_index=True)
        m, counts = build_event_map(both, self.spatial)
        cluster = next(c for c in m._children.values() if c.__class__.__name__ == "MarkerCluster")
        self.assertEqual(len(cluster._children), 2)
        self.assertEqual(counts["total"], 2)

    def test_override_requires_source_and_skips_blank_template_rows(self):
        empty = pd.DataFrame([{"no": "1", "lat": None, "lon": None, "sumber": None}])
        result = prepare_events(self.raw, self.spatial, overrides=empty)
        self.assertEqual(len(result), 284)
        invalid = pd.DataFrame([{"no": "1", "lat": -7, "lon": 107.6, "sumber": ""}])
        with self.assertRaises(ValueError):
            prepare_events(self.raw, self.spatial, overrides=invalid)
        valid = invalid.copy();valid["sumber"] = "Survei lapangan pengguna"
        result = prepare_events(self.raw, self.spatial, overrides=valid)
        self.assertEqual(result.iloc[0].status_koordinat, DIRECT)

    def test_simulation_pins_and_popup_follow_regional_status(self):
        for alert, color in [(None, 'lightblue'), (False, 'lightblue'), (True, 'red')]:
            m = build_simulation_map(self.spatial, alert)
            markers = [x for x in m._children.values() if isinstance(x, folium.Marker)]
            self.assertEqual(len(markers), len(self.spatial))
            for marker in markers:
                self.assertEqual(marker.icon.options['marker_color'], color)
            rendered = m.get_root().render()
            for text in ['Elevasi:', 'Kemiringan:', 'Jarak sungai:', 'Tutupan lahan:', 'bukan prediksi banjir pada titik ini']:
                self.assertIn(text, rendered)
            self.assertLess(rendered.index('var '+m.get_name()), rendered.index('L.control.zoom('))
            self.assertNotIn('AMAN DARI GENANGAN', rendered)

    def test_popup_escapes_user_text(self):
        row = self.events.iloc[56].copy()
        row["desa"] = "<script>alert(1)</script>"
        self.assertNotIn("<script>", event_popup(row))


if __name__ == "__main__":
    unittest.main()
