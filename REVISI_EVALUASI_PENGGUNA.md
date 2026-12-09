# Revisi antarmuka berdasarkan evaluasi 17 responden

Tanggal revisi: 14 Oktober 2026.

Revisi ini menindaklanjuti kuesioner dokumentasi visual pada 9–14 Oktober 2026. Terdapat 17 responden dan 170 penilaian dengan rata-rata 4,16 dari 5. Hasil tersebut menjadi dasar perbaikan antarmuka, bukan validasi ulang aplikasi setelah perubahan.

## Perubahan yang diterapkan

| Masukan | Perbaikan |
|---|---|
| Skor, probabilitas, dan status sulit dibedakan | Panduan singkat serta panel “Mengapa status ini muncul?” menunjukkan perbandingan skor aktual dengan ambang, memakai bahasa ringkas. |
| Lokasi dan ketelitian peta kurang jelas | Legenda membedakan koordinat rekap, perkiraan lokasi, dan titik referensi. Popup menampilkan desa, kecamatan, kabupaten, tanggal, ketelitian, serta sumber. Alamat jalan/RT/RW yang tidak tersedia disebutkan secara jelas. |
| Filter dan grafik perlu penjelasan | Filter kecamatan dan pencarian desa/lokasi hanya mengatur peta serta daftar. Grafik hujan memiliki judul, satuan, nama pos, dan petunjuk sumbu; dibuka melalui panel opsional. |
| Angka dan tulisan di ponsel terlalu kecil | Teks bantuan dan angka diperbesar, tersedia sakelar ukuran teks, popup peta diperbesar, dan kontrol memiliki area sentuh lebih besar. |
| Menginginkan tema terang | Tema terang dan gelap tersedia melalui menu bawaan Streamlit. Tema gelap tetap menjadi tampilan awal sesuai preferensi sebelumnya. |
| Menginginkan pilihan lebih ringkas | Panduan dibagi tiga tab, rincian tetap berada dalam panel yang dapat dibuka, dan peta simulasi memperoleh pilihan lapisan Peta jalan. |

Saran tindakan keselamatan otomatis belum ditambahkan karena perlu perumusan bersama pihak berwenang dan pengujian operasional. Data lokasi baru tidak direkayasa dari komentar responden. Masukan untuk memperinci alamat diterapkan sebatas kolom wilayah yang tersedia pada sumber.

## Fitur yang dipertahankan

- Dua mode utama: Pengujian dan Simulasi.
- Input manual tujuh hari, kategori cuaca dengan enam hari sebelumnya, masukan H-7, dan penyesuaian delapan hari per pos.
- Skor, probabilitas, dan status sebagai hasil utama. Rincian perhitungan tidak ditampilkan sebagai tabel teknis di halaman utama.
- Model aktif R1, 37 fitur, ambang, median, dan seluruh data sumber tetap sama dengan paket perbaikan sensitivitas.
- Peta maksimum 1.100 × 550 piksel; merah/biru pada simulasi mengikuti satu status regional. Peta historis tetap memakai merah/oranye/biru sesuai ketelitian lokasi.

## Menjalankan

Ekstrak paket, masuk ke folder `streamlit_revisi`, lalu jalankan:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Hentikan aplikasi lama sebelum menjalankan paket baru. Buka menu ⋮ → Settings/Pengaturan → Theme/Tema untuk memilih terang atau gelap. Peta dasar memerlukan internet.

## Pemeriksaan

Jalankan `python test_simulation.py`, `python -m unittest test_flood_map.py test_ui_review.py` untuk memeriksa konsistensi skor dan fungsi antarmuka. Catatan hasil pemeriksaan tersedia di `hasil/revisi_evaluasi_pengguna.json`.

Dokumentasi konfigurasi tema: https://docs.streamlit.io/develop/concepts/configuration/theming

Pemeriksaan fungsional lulus: 658 skor sesuai rekap, 60 profil cuaca, 288 perbandingan respons, delapan uji peta, dan dua uji filter/integrasi tampilan. Berkas model, metadata, jalur fitur, masukan simulasi, dan data CSV tetap identik. Pratinjau browser tidak dapat dilakukan karena pembatasan lingkungan; tampilan desktop/ponsel dan pemuatan lapisan peta melalui jaringan nyata masih perlu ditinjau pada perangkat pengguna.
