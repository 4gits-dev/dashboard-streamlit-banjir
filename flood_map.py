"""Pemetaan rekap banjir; koordinat kejadian dan referensi wilayah dipisahkan."""
import html
import math
import re
import unicodedata
from pathlib import Path

import folium
import pandas as pd
from folium.plugins import Fullscreen, MarkerCluster

DIRECT = "Koordinat dari rekap kejadian"
APPROX = "Perkiraan lokasi wilayah"
MISSING = "Belum ada koordinat"


def norm_name(value):
    if pd.isna(value):
        return ""
    text = unicodedata.normalize("NFKC", str(value)).lower().strip()
    text = re.sub(r"^(desa|kelurahan|kecamatan)\s+", "", text)
    text = re.sub(r"[^a-z0-9]", "", text)
    return {"astananyar": "astanaanyar"}.get(text, text)


def location_key(row, village_col="desa"):
    return tuple(norm_name(row.get(c)) for c in ("kabupaten", "kecamatan", village_col))


def parse_coordinate(value, axis):
    """Terima desimal atau derajat-menit-detik. Data rusak tetap kosong."""
    if pd.isna(value) or not str(value).strip():
        return float("nan")
    text = str(value).strip().upper().replace(",", ".")
    try:
        result = float(text)
    except ValueError:
        match = re.fullmatch(
            r"""\s*(\d{1,3})\s*[°º]\s*(\d{1,2})\s*['′]\s*(\d+(?:\.\d+)?)\s*["″]?\s*([NSEW])\s*""",
            text,
        )
        if not match:
            return float("nan")
        degrees, minutes, seconds = map(float, match.groups()[:3])
        direction = match[4]
        if minutes >= 60 or seconds >= 60:
            return float("nan")
        if direction not in ("NS" if axis == "lat" else "EW"):
            return float("nan")
        result = degrees + minutes / 60 + seconds / 3600
        if direction in "SW":
            result *= -1
    limit = 90 if axis == "lat" else 180
    return result if math.isfinite(result) and abs(result) <= limit else float("nan")


def valid_pair(lat, lon):
    # Cakupan konservatif Jawa Barat dan sekitarnya untuk menangkap salah tanda/
    # sumbu pada rekap lokal ini; bukan validasi batas administrasi.
    return pd.notna(lat) and pd.notna(lon) and -8 <= lat <= -5.5 and 106 <= lon <= 109


def parse_dates(values):
    result = pd.to_datetime(values, format="%m/%d/%Y", errors="coerce")
    other = result.isna()
    result.loc[other] = pd.to_datetime(values.loc[other], format="%Y-%m-%d", errors="coerce")
    return result.dt.normalize()


def prepare_events(raw, spatial, location_references=None, overrides=None):
    """Pertahankan satu baris per rekap, tanpa mengubah label/model."""
    events = raw.copy().reset_index(drop=True)
    events["tanggal_banjir"] = parse_dates(events["tanggal_banjir"])
    events["event_id"] = events["no"].astype(str)
    if events["event_id"].duplicated().any():
        raise ValueError("Kolom no pada rekap harus unik agar koordinat tidak salah dipasangkan.")
    events["lat_peta"] = events["lat"].map(lambda x: parse_coordinate(x, "lat"))
    events["lon_peta"] = events["lon"].map(lambda x: parse_coordinate(x, "lon"))
    ok = events.apply(lambda r: valid_pair(r.lat_peta, r.lon_peta), axis=1)
    events["status_koordinat"] = MISSING
    events["sumber_koordinat"] = ""
    events["catatan_peta"] = "Koordinat kejadian belum tersedia."
    events.loc[ok, "status_koordinat"] = DIRECT
    events.loc[ok, "sumber_koordinat"] = "rekap_banjir_bersih_2017_2026.csv"
    events.loc[ok, "catatan_peta"] = "Koordinat tercantum pada baris rekap; belum diverifikasi lapangan."
    events.loc[~ok, ["lat_peta", "lon_peta"]] = float("nan")
    keys = events.apply(location_key, axis=1)

    # Referensi wilayah tidak pernah menjadi koordinat kejadian pasti.
    references = {}
    for _, row in spatial.iterrows():
        ref = row.to_dict()
        ref.setdefault("kabupaten", "Kabupaten Bandung")
        lat, lon = parse_coordinate(ref.get("lat"), "lat"), parse_coordinate(ref.get("lon"), "lon")
        if valid_pair(lat, lon):
            references[location_key(ref, "desa_kelurahan")] = (
                lat, lon, "data_spasial_lengkap.csv",
                "Titik referensi pada desa dan kecamatan yang sama; bukan titik banjir pada tanggal ini.",
            )

    # Titik kejadian lain dipakai hanya sebagai orientasi desa+kecamatan+kabupaten
    # yang identik, bukan sebagai bukti lokasi banjir pada tanggal yang kosong.
    for idx in events.index[ok]:
        row = events.loc[idx]
        references.setdefault(keys[idx], (
            row.lat_peta, row.lon_peta,
            f"Rekap kejadian lain no. {row['no']}",
            "Referensi dari kejadian lain di wilayah dengan nama administrasi yang sama; lokasi tanggal ini belum diketahui.",
        ))
    if location_references is not None:
        if location_references.apply(location_key, axis=1).duplicated().any():
            raise ValueError("Referensi wilayah ganda. Gunakan satu baris per desa, kecamatan, dan kabupaten.")
        for _, row in location_references.iterrows():
            lat, lon = parse_coordinate(row.get("lat"), "lat"), parse_coordinate(row.get("lon"), "lon")
            if valid_pair(lat, lon) and pd.notna(row.get("sumber")):
                references[location_key(row)] = (
                    lat, lon, str(row["sumber"]),
                    str(row.get("catatan", "Titik referensi wilayah; bukan koordinat kejadian.")),
                )
    for idx in events.index[~ok]:
        ref = references.get(keys[idx])
        if ref:
            events.loc[idx, ["lat_peta", "lon_peta", "sumber_koordinat", "catatan_peta"]] = ref
            events.loc[idx, "status_koordinat"] = APPROX

    # Tambahan koordinat spesifik kejadian harus disertai nomor rekap dan sumber.
    if overrides is not None and not overrides.empty:
        if overrides["no"].astype(str).duplicated().any():
            raise ValueError("Nomor rekap ganda pada koordinat_kejadian_tambahan.csv.")
        for _, row in overrides.iterrows():
            if all(pd.isna(row.get(c)) or not str(row.get(c)).strip() for c in ("lat", "lon", "sumber")):
                continue
            idxs = events.index[events["event_id"].eq(str(row["no"]))]
            lat, lon = parse_coordinate(row.get("lat"), "lat"), parse_coordinate(row.get("lon"), "lon")
            if not len(idxs) or not valid_pair(lat, lon) or pd.isna(row.get("sumber")) or not str(row["sumber"]).strip():
                raise ValueError(f"Koordinat tambahan no. {row['no']} tidak valid atau sumber kosong.")
            idx = idxs[0]
            events.loc[idx, ["lat_peta", "lon_peta"]] = [lat, lon]
            events.loc[idx, "status_koordinat"] = DIRECT
            events.loc[idx, "sumber_koordinat"] = str(row["sumber"])
            events.loc[idx, "catatan_peta"] = str(row.get("catatan", "Koordinat tambahan spesifik kejadian."))
    return events


def load_events(directory, spatial):
    directory = Path(directory)
    raw = pd.read_csv(directory / "rekap_banjir_bersih_2017_2026.csv")
    ref_file = directory / "referensi_lokasi_tambahan.csv"
    overrides_file = directory / "koordinat_kejadian_tambahan.csv"
    refs = pd.read_csv(ref_file) if ref_file.exists() else None
    overrides = pd.read_csv(overrides_file, dtype={"no": str}) if overrides_file.exists() else None
    return prepare_events(raw, spatial, refs, overrides)


def filter_events(events, start=None, end=None):
    result = events.copy()
    if start is not None:
        result = result[result.tanggal_banjir >= pd.Timestamp(start).normalize()]
    if end is not None:
        result = result[result.tanggal_banjir <= pd.Timestamp(end).normalize()]
    return result.sort_values(["tanggal_banjir", "event_id"], kind="stable")


def map_counts(events):
    return {
        "total": len(events),
        "direct": int(events.status_koordinat.eq(DIRECT).sum()),
        "approx": int(events.status_koordinat.eq(APPROX).sum()),
        "missing": int(events.status_koordinat.eq(MISSING).sum()),
    }


def filter_location(events, district='Semua kecamatan', query=''):
    """Filter tampilan saja; tidak menyentuh label maupun masukan prediksi."""
    result = events.copy()
    if district != 'Semua kecamatan':
        result = result[result.kecamatan.fillna('').astype(str).eq(district)]
    query = str(query).strip().casefold()
    if query:
        location = result[['desa', 'kecamatan', 'kabupaten']].fillna('').astype(str).agg(' '.join, axis=1).str.casefold()
        result = result[location.str.contains(query, regex=False)]
    return result


def esc(value):
    return html.escape("-" if pd.isna(value) else str(value), quote=True)


def event_popup(row):
    date = row.tanggal_banjir.strftime("%d-%m-%Y") if pd.notna(row.tanggal_banjir) else "Tanggal belum valid"
    height = pd.to_numeric(row.get("tinggi_banjir_m"), errors="coerce")
    height_text = f"{height:.2f} m" if pd.notna(height) else "Tidak tercatat"
    source = esc(row.sumber_koordinat)
    if str(row.sumber_koordinat).startswith(("https://", "http://")):
        source = f'<a href="{source}" target="_blank" rel="noopener noreferrer">Sumber koordinat</a>'
    return f"""
    <div style="font:16px/1.5 Arial;max-width:330px;color:#18212f;background:white">
    <strong>{esc(row.desa)}</strong><br>
    {esc(row.kecamatan)}, {esc(row.kabupaten)}<hr>
    Alamat jalan/RT/RW tidak tersedia pada rekap.<br>
    <b>Kejadian tercatat: {date}</b><br>
    No. rekap: {esc(row['no'])}<br>Jam (sesuai rekap): {esc(row.get('jam'))}<br>
    Tinggi banjir tercatat: {height_text}<br>
    <b>{esc(row.status_koordinat)}</b><br>
    {esc(row.catatan_peta)}<br>
    Koordinat tampilan: {row.lat_peta:.6f}, {row.lon_peta:.6f}<br>
    Sumber: {source}
    </div>"""


def reference_popup(row, status_text):
    """Atribut spasial untuk konteks tampilan, tidak masuk inferensi model."""
    def number(column, digits, suffix):
        value = pd.to_numeric(row.get(column), errors="coerce")
        return f"{value:.{digits}f} {suffix}" if pd.notna(value) else "Tidak tersedia"
    return (
        '<div style="font:16px/1.5 Arial;max-width:300px;color:#18212f;background:white">'
        f'<b>{esc(row.get("desa_kelurahan"))}</b><br>'
        f'Kecamatan: {esc(row.get("kecamatan"))}<br>Kabupaten Bandung<hr>'
        'Lokasi referensi stasiun/titik pantau.<br>'
        f'Elevasi: {number("elevasi_m", 1, "mdpl")}<br>'
        f'Kemiringan: {number("kemiringan_derajat", 2, "°")}<br>'
        f'Jarak sungai: {number("jarak_sungai_m", 1, "m")}<br>'
        f'Tutupan lahan: {esc(row.get("tutupan_lahan"))}<hr>'
        f'{esc(status_text)}<br>'
        '<i>Atribut spasial hanya sebagai konteks wilayah. '
        'Penanda bukan prediksi banjir pada titik ini.</i></div>'
    )


def build_simulation_map(spatial, alert=None):
    """Warna pin mengikuti status regional, bukan aturan elevasi per desa."""
    points = []
    for _, row in spatial.iterrows():
        lat, lon = parse_coordinate(row.get("lat"), "lat"), parse_coordinate(row.get("lon"), "lon")
        if valid_pair(lat, lon):
            points.append((lat, lon, row))
    center = [sum(p[0] for p in points)/len(points), sum(p[1] for p in points)/len(points)] if points else [-6.98, 107.65]
    m = folium.Map(location=center, zoom_start=11, tiles=None, control_scale=True, zoom_control=False)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri, Maxar, Earthstar Geographics, and the GIS User Community",
        name="Satelit", max_zoom=19,
    ).add_to(m)
    folium.TileLayer('OpenStreetMap', name='Peta jalan', show=False).add_to(m)
    # Same pin shape and compact controls as the supplied screenshots.
    from branca.element import MacroElement, Template
    zoom = MacroElement()
    zoom._template = Template('''{% macro script(this, kwargs) %}
        L.control.zoom({position: "topright"}).addTo({{this._parent.get_name()}});
        {% endmacro %}''')
    m.add_child(zoom)
    Fullscreen(position="topright").add_to(m)
    color = "red" if alert else "lightblue"
    status = ('Status regional: WASPADA BANJIR.' if alert else
              'Status regional: BELUM TERINDIKASI. Bukan jaminan bebas banjir.' if alert is False else
              'Simulasi belum dijalankan. Biru menunjukkan titik referensi awal.')
    for lat, lon, row in points:
        folium.Marker(
            [lat, lon], tooltip=f'{esc(row.get("desa_kelurahan"))} | {status}',
            icon=folium.Icon(color=color, icon="warning-sign" if alert else "info-sign"),
            popup=folium.Popup(reference_popup(row, status), max_width=330),
        ).add_to(m)
    folium.LayerControl(collapsed=True, position='topleft').add_to(m)
    return m


def build_event_map(events, spatial, show_references=False):
    mapped = events.dropna(subset=["lat_peta", "lon_peta"])
    m = folium.Map(location=[-6.98, 107.65], zoom_start=11, tiles=None, control_scale=True)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri, Maxar, Earthstar Geographics, and the GIS User Community",
        name="Satelit", overlay=False, max_zoom=19,
    ).add_to(m)
    folium.TileLayer("OpenStreetMap", name="Peta jalan", show=False).add_to(m)
    Fullscreen(position="topright").add_to(m)
    cluster = MarkerCluster(
        name=f"Kejadian banjir ({len(mapped)} rekap)",
        options={"spiderfyOnMaxZoom": True, "showCoverageOnHover": False},
    ).add_to(m)
    for _, row in mapped.iterrows():
        color = "red" if row.status_koordinat == DIRECT else "orange"
        date = row.tanggal_banjir.strftime("%d-%m-%Y") if pd.notna(row.tanggal_banjir) else "Tanggal belum valid"
        folium.Marker(
            [float(row.lat_peta), float(row.lon_peta)],
            tooltip=f"{date} | {esc(row.desa)} | {esc(row.status_koordinat)} | #{esc(row['no'])}",
            popup=folium.Popup(event_popup(row), max_width=360),
            icon=folium.Icon(color=color, icon="warning-sign" if color == "red" else "info-sign"),
        ).add_to(cluster)
    refs = folium.FeatureGroup(name="Titik referensi spasial (bukan status aman)", show=show_references).add_to(m)
    for _, row in spatial.iterrows():
        lat, lon = parse_coordinate(row.get("lat"), "lat"), parse_coordinate(row.get("lon"), "lon")
        if valid_pair(lat, lon):
            folium.Marker(
                [lat, lon], icon=folium.Icon(color="lightblue", icon="info-sign"),
                tooltip=f"Referensi: {esc(row.get('desa_kelurahan'))}",
                popup=folium.Popup(
                    reference_popup(row, "Referensi wilayah: tidak menyatakan ada/tidaknya banjir pada tanggal ini."),
                    max_width=330,
                ),
            ).add_to(refs)
    if len(mapped):
        m.fit_bounds(mapped[["lat_peta", "lon_peta"]].values.tolist(), padding=(45, 45), max_zoom=14)
    folium.LayerControl(collapsed=False).add_to(m)
    return m, map_counts(events)


def display_table(events):
    out = events.copy()
    out["tanggal_banjir"] = out.tanggal_banjir.dt.strftime("%d-%m-%Y").fillna("Tanggal belum valid")
    cols = ["no", "tanggal_banjir", "desa", "kecamatan", "kabupaten", "jam",
            "tinggi_banjir_m", "status_koordinat", "lat_peta", "lon_peta", "sumber_koordinat"]
    return out[cols].rename(columns={
        "no": "No. rekap", "tanggal_banjir": "Tanggal", "desa": "Desa / lokasi",
        "kecamatan": "Kecamatan", "kabupaten": "Kabupaten / kota", "jam": "Jam (rekap)",
        "tinggi_banjir_m": "Tinggi (m)", "status_koordinat": "Ketelitian lokasi",
        "lat_peta": "Lintang", "lon_peta": "Bujur", "sumber_koordinat": "Sumber koordinat",
    })
