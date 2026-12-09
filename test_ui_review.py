"""Regresi filter tampilan: tidak mengubah skor, sumber data, atau dua mode."""
import unittest
import pandas as pd
from streamlit.testing.v1 import AppTest
from model_pipeline import ROOT
from flood_map import filter_location, filter_events, load_events


class ReviewTests(unittest.TestCase):
    def test_location_filters_preserve_records(self):
        spatial = pd.read_csv(ROOT / 'data_spasial_lengkap.csv')
        events = load_events(ROOT, spatial)
        original = events.copy(deep=True)
        expected = events[events.kecamatan.eq('Baleendah')]
        actual = filter_location(events, 'Baleendah')
        self.assertEqual(actual.event_id.tolist(), expected.event_id.tolist())
        found = filter_location(events, query=' aNdIr ')
        self.assertGreater(len(found), 0)
        self.assertTrue(found.desa.str.casefold().str.contains('andir', regex=False).all())
        self.assertEqual(len(filter_location(events, query='[tidak-ada]')), 0)
        pd.testing.assert_frame_equal(events, original)

    def test_filter_does_not_change_prediction(self):
        at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=60).run()
        self.assertFalse(at.exception)
        self.assertEqual(at.sidebar.radio[0].options, ['Pengujian', 'Simulasi'])
        score = next(m.value for m in at.metric if m.label == 'Skor model')
        period = next(r for r in at.radio if r.label == 'Kejadian yang ditampilkan')
        period.set_value('Semua tanggal').run()
        at.selectbox(key='filter_kecamatan').set_value('Baleendah').run()
        at.text_input(key='cari_lokasi').set_value('Andir').run()
        self.assertFalse(at.exception)
        self.assertEqual(next(m.value for m in at.metric if m.label == 'Skor model'), score)
        table = at.dataframe[-1].value
        self.assertGreater(len(table), 0)
        self.assertTrue(table['Kecamatan'].eq('Baleendah').all())
        self.assertTrue(table['Desa / lokasi'].str.casefold().str.contains('andir', regex=False).all())
        at.text_input(key='cari_lokasi').set_value('tidak ada lokasi ini').run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.dataframe[-1].value), 0)
        self.assertEqual(next(m.value for m in at.metric if m.label == 'Skor model'), score)


if __name__ == '__main__':
    unittest.main()
