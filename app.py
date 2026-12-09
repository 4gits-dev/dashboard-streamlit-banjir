"""Dua mode dengan kontrol simulasi lama dan jalur inferensi hasil revisi."""
import hashlib
import numpy as np
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium
from model_pipeline import ROOT, BASE, STATIONS, load_bundle, load_data, make_features
from deployment_model import load_deployment_bundle
from simulation_inputs import WEATHER_PROFILE, weekly_frame
from flood_map import load_events, filter_events, build_event_map, build_simulation_map, display_table, filter_location

st.set_page_config(page_title='Prediksi Banjir Kabupaten Bandung', page_icon='🌍', layout='wide')
st.markdown('''<style>
.block-container {max-width:1440px; padding:2.5rem 3rem 3rem;}
[data-testid="stMetricValue"] {font-size:2rem;}
[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.22); border-radius:12px; padding:1rem;}
[data-testid="stNumberInput"] input {font-size:1.15rem; min-height:44px;}
button {min-height:44px;}
[data-testid="stSidebar"] .stButton button {width:100%;}
@media (max-width:900px) {.block-container {padding:2rem 1.2rem;}}
</style>''', unsafe_allow_html=True)

@st.cache_resource
def resources():
    model, meta = load_deployment_bundle()
    raw, labels, _ = load_data()
    spatial = pd.read_csv(ROOT / 'data_spasial_lengkap.csv')
    events = load_events(ROOT, spatial)
    events = events[events.kabupaten.str.strip().str.casefold().eq('kabupaten bandung')]
    features = make_features(raw, pd.Series(meta['medians']))
    return model, meta, raw, labels, spatial, events, features

model, meta, raw, labels, spatial, events, features = resources()
st.title('🌍 Sistem Prediksi Banjir Kabupaten Bandung')
st.markdown('Prediksi banjir hari berikutnya berbasis **XGBoost**, menggunakan riwayat curah hujan tiga pos dan pola musiman.')
st.caption('Cakupan prediksi: Kabupaten Bandung, satu hari ke depan. Peta menyajikan laporan historis atau status regional; bukan prediksi lokasi per desa.')
st.sidebar.header('⚙️ Skenario Uji')
mode = st.sidebar.radio('Pilih mode', ['Pengujian', 'Simulasi'])
large_text = st.sidebar.toggle('Teks lebih besar', value=True, help='Memperbesar tulisan bantuan, label, dan angka agar lebih mudah dibaca pada ponsel.')
if large_text:
    st.markdown('''<style>
    [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li,
    [data-testid="stWidgetLabel"] p {font-size:1.1rem; line-height:1.65;}
    [data-testid="stCaptionContainer"] p {font-size:1rem;}
    [data-testid="stMetricValue"] {font-size:2.25rem;}
    </style>''', unsafe_allow_html=True)
st.sidebar.caption('Tema terang/gelap: buka menu ⋮ di kanan atas → Settings/Pengaturan → Theme/Tema.')
with st.expander('📖 Panduan singkat', expanded=False):
    guide, result_help, map_help = st.tabs(['Mulai di sini', 'Skor dan status', 'Membaca peta'])
    with guide:
        st.markdown('**Pengujian:** pilih tanggal pengamatan di panel samping. Hasil berlaku untuk esok harinya dan dibandingkan dengan laporan yang tersedia.\n\n**Simulasi:** pilih input manual tujuh hari atau kategori cuaca, periksa riwayat tambahan H-7, lalu tekan **Jalankan Simulasi**. Di ponsel, buka panel samping melalui tombol panah di kiri atas.')
    with result_help:
        st.markdown('**Skor model** adalah angka 0–1. **Probabilitas model** menampilkan angka yang sama dalam persen. Keduanya belum dikalibrasi dan bukan tingkat akurasi.\n\n**Ambang keputusan** adalah batas yang digunakan untuk menentukan status. Skor yang mencapai atau melewati batas menghasilkan **waspada**; skor di bawahnya menghasilkan **belum terindikasi**. Skor kecil masih dapat melewati batas tersebut.')
    with map_help:
        st.markdown('**Pengujian:** merah = koordinat laporan; oranye = perkiraan lokasi wilayah; biru = titik referensi. Klik pin untuk tanggal, wilayah, dan sumber koordinat. Lingkaran bernomor adalah kumpulan pin; klik untuk membukanya.\n\n**Simulasi:** seluruh pin mengikuti satu status regional. Merah berarti waspada, biru berarti belum terindikasi atau belum dihitung sesuai keterangan. Warna tersebut tidak menetapkan desa yang akan banjir.\n\nCitra satelit adalah peta dasar, bukan pengamatan banjir langsung. Pilih lapisan **Peta jalan** untuk membaca nama wilayah.')


def status_banner(positive):
    if positive:
        st.error('🚨 STATUS WASPADA BANJIR')
    else:
        st.info('ℹ️ STATUS BELUM TERINDIKASI BANJIR')


def rainfall_summary(row):
    st.markdown('### 🔎 Ringkasan Curah Hujan')
    cols = st.columns(3)
    for column, window in zip(cols, [3, 5, 7]):
        value = float(row[[f'{c}_{window}hari' for c in BASE]].iloc[0].mean())
        column.metric(f'Akumulasi {window} Hari', f'{value:.2f} mm')
    st.caption('Rata-rata akumulasi tiga pos, termasuk hari pengamatan; nilai kosong mengikuti pengisian median latih.')


def rain_chart(frame, *, simulation=False):
    with st.expander('📈 Lihat grafik hujan dan cara membacanya'):
        st.markdown('**Curah hujan harian per pos (mm)**')
        st.caption('Sumbu mendatar menunjukkan tanggal; sumbu tegak menunjukkan hujan dalam milimeter. Setiap garis mewakili satu pos. Puncak lebih tinggi berarti hujan lebih banyak, bukan tinggi genangan atau kepastian banjir.')
        data = frame.rename(columns={c: s.title() for c, s in zip(BASE, STATIONS)}).copy()
        data.index.name = 'Tanggal'
        st.line_chart(data, x_label='Tanggal', y_label='Curah hujan (mm)', color=['#2563EB', '#D97706', '#16A34A'])
        st.caption('Grafik mengikuti masukan simulasi, termasuk H-7. Sel kosong tidak digambar; model mengisinya dengan median latih.' if simulation else 'Grafik menampilkan pengamatan asli delapan hari; sel kosong berarti pengamatan tidak tersedia. Model menggunakan median latih untuk nilai yang kosong.')


def show_result(row, day, *, actual=None):
    score = float(model.predict_proba(row[meta['features']])[:, 1][0])
    positive = score >= meta['threshold']
    target = day + pd.Timedelta(days=1)
    if actual is not None:
        left, right = st.columns(2, gap='large')
        with left:
            st.subheader(f'📊 Pengujian {target:%d-%m-%Y}')
            st.caption(f'Data hujan sampai {day:%d-%m-%Y}; sasaran hari berikutnya.')
            st.metric('Curah hujan tanggal pengamatan', f"{float(row.iloc[0]['curah_hujan_rata2_mm']):.2f} mm", help='Rata-rata tiga pos pada tanggal pengamatan, bukan hujan pada tanggal sasaran.')
            st.metric('Probabilitas model', f'{score:.2%}', help='Skor yang ditampilkan dalam persen, belum merupakan peluang kejadian yang terkalibrasi.')
            st.metric('Skor model', f'{score:.4f}', help='Keluaran 0–1; dibandingkan dengan ambang untuk menentukan status.')
        with right:
            status_banner(positive)
            if len(actual):
                st.info(f'Label aktual: **ADA LAPORAN BANJIR** — {len(actual)} laporan tercatat.')
                heights = pd.to_numeric(actual.tinggi_banjir_m, errors='coerce')
                if heights.notna().any():
                    st.write(f'Tinggi banjir maksimum yang tercatat: **{heights.max():.2f} m**')
                st.caption('Wilayah administratif: Kabupaten Bandung')
            else:
                st.info(f'Label aktual: tidak ada laporan banjir pada {target:%d-%m-%Y} dalam rekap.')
        if positive == bool(len(actual)):
            st.success('Status prediksi sesuai dengan label pada rekap kejadian.')
        else:
            st.warning('Status prediksi berbeda dari label pada rekap kejadian.')
    else:
        st.subheader('📍 Prediksi Kabupaten Bandung')
        st.caption(f'Skenario {day:%d-%m-%Y} — prediksi untuk {target:%d-%m-%Y}.')
        status_banner(positive)
        st.write('Model mengindikasikan potensi banjir pada tanggal sasaran.' if positive else
                 'Model belum mengindikasikan banjir pada tanggal sasaran. Tetap perhatikan kondisi setempat.')
        a, b = st.columns(2)
        a.metric('Probabilitas model', f'{score:.2%}')
        b.metric('Skor model', f'{score:.4f}')
    st.caption('Skor 0–1 dan probabilitas persen merupakan keluaran yang sama dan belum dikalibrasi; bukan nilai akurasi atau kepastian kejadian.')
    with st.expander('Mengapa status ini muncul?'):
        relation = 'mencapai atau melewati' if positive else 'berada di bawah'
        st.write(f"Skor {score:.6f} ({score:.2%}) {relation} ambang {meta['threshold']:.6f} ({meta['threshold']:.2%}). Karena itu, statusnya **{'waspada banjir' if positive else 'belum terindikasi banjir'}**.")
        st.caption('Status berlaku untuk tanggal sasaran dan seluruh wilayah kajian. Status belum terindikasi bukan jaminan bebas banjir; status waspada bukan kepastian kejadian.')
    rainfall_summary(row)
    return positive


def show_map(selected, *, references=False, simulation=False, alert=None, key='peta'):
    if simulation:
        map_view = build_simulation_map(spatial, alert=alert)
        if alert is None:
            st.caption('Peta dalam tampilan awal (biru). Jalankan simulasi untuk memperbarui status wilayah.')
        elif alert:
            st.error('Merah: status regional WASPADA BANJIR berdasarkan hasil simulasi.')
        else:
            st.info('Biru: status regional BELUM TERINDIKASI BANJIR berdasarkan hasil simulasi.')
        st.caption('Warna diterapkan pada titik referensi untuk memperlihatkan status regional. Klik pin untuk rincian wilayah; warna tidak menyatakan prediksi banjir pada titik tersebut.')
    else:
        map_view, counts = build_event_map(selected, spatial, show_references=references)
        st.caption('Merah: koordinat laporan banjir. Oranye: perkiraan lokasi wilayah dari laporan. Biru: titik referensi, bukan pernyataan bebas banjir.')
        cols = st.columns(4)
        for col, label, name in zip(cols, ['Kejadian dalam pilihan', 'Koordinat dari rekap', 'Perkiraan lokasi wilayah', 'Belum terpetakan'], ['total', 'direct', 'approx', 'missing']):
            col.metric(label, counts[name])
        if not counts['total']:
            st.info('Tidak ada laporan yang cocok dengan filter peta. Kondisi ini tidak membuktikan wilayah bebas banjir. Perluas tanggal atau wilayah untuk melihat laporan lain.')
        if counts['missing']:
            st.warning(f"{counts['missing']} laporan belum memiliki koordinat dan tetap dicantumkan pada daftar. Lokasinya tidak ditebak menjadi pin.")
        st.caption('Lingkaran bernomor mengelompokkan pin yang berdekatan; warnanya bukan tingkat bahaya. Klik untuk melihat pin satu per satu.')
    st.caption('Pilih Satelit/Peta jalan pada kontrol lapisan. Peta dasar memerlukan internet dan tidak menunjukkan kondisi banjir secara langsung.')
    # Matches the reference screenshots: cap width instead of stretching across a large monitor.
    with st.container(width=1100):
        st_folium(map_view, height=550, use_container_width=True, returned_objects=[], key=key)
    if not simulation:
        with st.expander('Lihat daftar tanggal dan lokasi kejadian'):
            table = display_table(selected)
            st.dataframe(table, hide_index=True, width='stretch')
            st.download_button('Unduh daftar kejadian', table.to_csv(index=False).encode('utf-8-sig'), 'rincian_kejadian.csv', 'text/csv')


if mode == 'Pengujian':
    st.sidebar.caption('📚 Riwayat asli: menggunakan data hujan yang pernah tercatat.')
    day = pd.Timestamp(st.sidebar.date_input(
        'Tanggal pengamatan', pd.Timestamp('2024-09-10').date(),
        min_value=pd.Timestamp(meta['test_start']).date(),
        max_value=pd.Timestamp(meta['test_end']).date()))
    target = day + pd.Timedelta(days=1)
    actual = filter_events(events, target, target)
    show_result(features.loc[[day]], day, actual=actual)
    rain_chart(raw.loc[day-pd.Timedelta(days=7):day])
    st.divider()
    st.subheader('🛰️ Peta Satelit & Lokasi Kejadian Banjir')
    period = st.radio('Kejadian yang ditampilkan', ['Tanggal hasil pengujian', 'Pilih tanggal kejadian', 'Rentang tanggal', 'Semua tanggal'], horizontal=True)
    selected = actual
    if period == 'Semua tanggal':
        selected = events
        st.caption('Seluruh riwayat kejadian dalam rekap. Hasil model tetap untuk tanggal pengujian yang dipilih.')
    elif period == 'Pilih tanggal kejadian':
        dates = sorted(events.tanggal_banjir.dropna().dt.date.unique())
        event_day = st.selectbox('Tanggal kejadian banjir', dates, format_func=lambda x: x.strftime('%d-%m-%Y'))
        selected = filter_events(events, event_day, event_day)
        st.caption('Tanggal ini mengatur laporan pada peta. Tanggal prediksi model tetap mengikuti panel kiri.')
    elif period == 'Rentang tanggal':
        left, right = st.columns(2)
        start = left.date_input('Dari tanggal', events.tanggal_banjir.min().date())
        end = right.date_input('Sampai tanggal', events.tanggal_banjir.max().date())
        if start > end:
            st.error('Tanggal awal harus sebelum atau sama dengan tanggal akhir.')
            st.stop()
        selected = filter_events(events, start, end)
        st.caption('Filter ini hanya mengatur riwayat pada peta; hasil model tetap mengikuti tanggal pengujian.')
    else:
        st.caption(f'Lokasi laporan pada tanggal sasaran {target:%d-%m-%Y}.')
    st.caption('Filter di bawah hanya mengubah laporan pada peta dan daftar; skor serta status pengujian di atas tetap sama.')
    left, right = st.columns(2)
    district = left.selectbox('Kecamatan pada peta', ['Semua kecamatan'] + sorted(selected.kecamatan.dropna().astype(str).unique().tolist()), key='filter_kecamatan')
    query = right.text_input('Cari desa atau lokasi', placeholder='Contoh: Andir', key='cari_lokasi')
    selected = filter_location(selected, district, query)
    references = st.checkbox('Tampilkan titik referensi spasial', value=not len(selected), help='Titik biru memberi orientasi wilayah, bukan menandai desa yang dipastikan aman.')
    show_map(selected, references=references, key='peta_pengujian')
else:
    st.sidebar.caption('🌦️ Atur hujan satu minggu, lalu jalankan prediksi hari berikutnya.')
    day = pd.Timestamp(st.sidebar.date_input('Tanggal Skenario', pd.Timestamp.today().date()))
    method = st.sidebar.radio('Metode Input Cuaca', ['Input Manual 7 Hari', 'Kategori Cuaca + 6 Hari Sebelumnya'])
    weather = method == 'Kategori Cuaca + 6 Hari Sebelumnya'
    if weather:
        category = st.sidebar.selectbox('Kategori Cuaca Hari Ini', list(WEATHER_PROFILE), key='kategori_cuaca')
        profile = WEATHER_PROFILE[category]
        if st.session_state.get('profil_aktif') != category:
            for i in range(1, 7):
                st.session_state[f'weather_h{i}'] = profile[i]
            st.session_state.profil_aktif = category
        today = profile[0]
        st.sidebar.info(f'Nilai contoh hari ini: **{today:.0f} mm**.')
        st.sidebar.caption('Kategori ini adalah skenario contoh seperti aplikasi lama, bukan prakiraan cuaca langsung. Hujan enam hari sebelumnya dapat diubah.')
        prefix = 'weather'
    else:
        profile = [20., 10., 5., 5., 5., 2., 2.]
        prefix = 'manual'
        today = st.sidebar.number_input('Curah Hujan Hari Ini (mm)', min_value=0., value=profile[0], step=1., key='manual_today')
    rainfall = [today]
    for i in range(1, 7):
        key = f'{prefix}_h{i}'
        if key not in st.session_state:
            st.session_state[key] = profile[i]
        rainfall.append(st.sidebar.number_input(f'H-{i} (mm)', min_value=0., step=1., key=key))
    st.sidebar.caption('H-1 adalah sehari sebelum tanggal skenario. Tujuh nilai ini digunakan sebagai asumsi hujan yang sama pada ketiga pos.')
    h7 = st.sidebar.number_input('Riwayat tambahan H-7 (mm)', min_value=0., value=0., step=1., key='sim_h7')
    st.sidebar.caption('H-7 melengkapi kebutuhan riwayat model. Nol di sini berarti asumsi tidak hujan; ubah jika ada pengukuran. Tidak ada hujan historis yang dimasukkan otomatis.')
    frame = weekly_frame(day, rainfall, h7=h7)
    st.caption(f'{method} · pengamatan {day-pd.Timedelta(days=6):%d-%m-%Y} sampai {day:%d-%m-%Y} · sasaran {day+pd.Timedelta(days=1):%d-%m-%Y}.')
    st.write('Masukkan hujan pada panel kiri, kemudian pilih **Jalankan Simulasi**. Anda juga dapat menyesuaikan nilai setiap pos di bawah ini.')
    with st.expander('Sesuaikan data per pos dan riwayat tambahan (opsional)'):
        previous = day-pd.Timedelta(days=7)
        st.caption(f'Hari tambahan H-7 ({previous:%d-%m-%Y}) mengikuti masukan panel kiri: {h7:g} mm. Semua delapan hari terlihat pada tabel; tidak ada pengisian riwayat tersembunyi.')
        st.caption('Tujuh baris terakhir mengikuti masukan panel kiri. Ganti jika hujan antarpos berbeda; kosong berarti tidak tersedia, sedangkan 0 berarti tidak hujan. Mengubah tanggal atau masukan panel kiri akan menyusun ulang tabel ini.')
        # New inputs deliberately reset optional edits, avoiding stale values across scenarios.
        fingerprint = hashlib.sha256(frame.to_csv().encode()).hexdigest()[:16]
        values = st.data_editor(frame, width='stretch', key='per_pos_'+fingerprint, column_config={
            c: st.column_config.NumberColumn(s.title()+' (mm)', min_value=0., step=.1, format='%.1f')
            for c, s in zip(BASE, STATIONS)})
    st.caption('H-7 mengikuti masukan panel kiri. Kosong pada tabel opsional berarti data tidak tersedia dan akan menggunakan median latih; isi 0 untuk tidak hujan.')
    rain_chart(values, simulation=True)
    submitted = st.sidebar.button('🚀 Jalankan Simulasi', type='primary')
    signature = hashlib.sha256((str(day)+method+values.to_csv()).encode()).hexdigest()
    alert = None
    if submitted:
        values = values.apply(pd.to_numeric, errors='coerce')
        if (values < 0).any().any() or np.isinf(values.to_numpy()).any():
            st.error('Curah hujan harus berupa angka nol atau positif.')
        else:
            st.session_state['simulasi_terkirim'] = signature
    if st.session_state.get('simulasi_terkirim') == signature:
        alert = show_result(make_features(values, pd.Series(meta['medians'])).loc[[day]], day)
    else:
        st.info('Hasil skor, probabilitas, dan status akan muncul setelah simulasi dijalankan.')
    st.divider()
    st.subheader('🛰️ Peta Satelit & Status Wilayah')
    show_map(events.iloc[:0], simulation=True, alert=alert, key=f'peta_simulasi_{alert}')

st.caption('Bojongsoang · Dayeuhkolot · Sapan | Purwarupa penelitian · Model perbaikan 12 Oktober 2026 · Antarmuka 14 Oktober 2026')
