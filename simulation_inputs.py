"""Adaptasi input mingguan UI; pembentukan fitur tetap di model_pipeline."""
import numpy as np
import pandas as pd
from model_pipeline import BASE

# Nilai contoh dari aplikasi awal, bukan prakiraan cuaca atau batas resmi intensitas.
# Urutan: hari pengamatan, H-1, ..., H-6.
WEATHER_PROFILE = {
    'Cerah / Berawan': [0., 0., 0., 0., 0., 0., 0.],
    'Gerimis / Hujan Ringan': [10., 5., 5., 3., 3., 2., 2.],
    'Hujan Sedang': [30., 15., 10., 8., 5., 5., 3.],
    'Hujan Lebat': [65., 35., 25., 15., 10., 8., 5.],
    'Cuaca Ekstrem / Badai': [120., 70., 50., 30., 20., 15., 10.],
}


def weekly_frame(day, rainfall, raw=None, h7=0.):
    """Tujuh input dan H-7 eksplisit dibagikan ke tiga pos.

    Tidak mengambil hujan historis tersembunyi. H-7 default nol adalah asumsi
    skenario yang ditampilkan pada UI, bukan imputasi data pengamatan.
    """
    day = pd.Timestamp(day).normalize()
    values = np.asarray(rainfall, dtype=float)
    if values.shape != (7,) or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError('Masukkan tujuh nilai hujan yang bernilai nol atau positif.')
    frame = pd.DataFrame(index=pd.date_range(day-pd.Timedelta(days=7), day), columns=BASE, dtype=float)
    frame.index.name = 'Tanggal'
    frame.iloc[1:] = np.repeat(values[::-1, None], len(BASE), axis=1)
    if not np.isfinite(h7) or h7 < 0:
        raise ValueError('H-7 harus bernilai nol atau positif.')
    frame.iloc[0] = float(h7)
    return frame
