# Dashboard banjir dengan perbaikan sensitivitas dan evaluasi pengguna

Revisi antarmuka 14 Oktober 2026 berdasarkan 17 responden dijelaskan pada `REVISI_EVALUASI_PENGGUNA.md`. Model aktif tetap menggunakan versi perbaikan 12 Oktober 2026.

Paket ini mempertahankan tampilan gelap, dua mode (Pengujian dan Simulasi), input manual tujuh hari, kategori cuaca, peta maksimum 1.100 × 550 piksel, serta popup wilayah. Aplikasi kini memuat model perbaikan R1; model D dan seluruh eksperimen A–D tetap disimpan sebagai bukti penelitian sebelumnya.

## Menjalankan

Ekstrak paket ke folder baru. Gunakan Python 3.12, masuk ke folder `streamlit_revisi`, lalu:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Jalankan dari folder paket ini agar tema dan model yang dimuat sesuai. Hentikan proses aplikasi sebelumnya jika masih memakai port yang sama.

## Perubahan masukan simulasi

- Manual: masukkan hujan hari skenario dan enam hari sebelumnya.
- Cuaca: pilih profil contoh; enam hari sebelumnya dapat diubah. Ini bukan prakiraan langsung.
- H-7 sekarang tampak sebagai masukan tersendiri. Default 0 berarti asumsi skenario tanpa hujan, bukan data historis. Tidak ada penambahan riwayat historis otomatis.
- Semua delapan hari dapat diperiksa dan disesuaikan per pos dalam panel opsional. Nilai 0 tetap 0. Sel kosong menggunakan median latih 6/5/4 mm.
- Tujuh nilai utama dan H-7 diterapkan sama pada tiga pos sampai pengguna mengubah tabel per pos. Mengubah tanggal atau nilai utama menyusun ulang tabel tersebut.
- Perubahan masukan mengharuskan simulasi dijalankan kembali. Hasil bertahan selama input sama.

Merah pada simulasi mengikuti status regional waspada, biru mengikuti status belum terindikasi. Sebelum dihitung, biru diberi keterangan tampilan awal. Pin tidak memprediksi kejadian per desa. Peta riwayat memisahkan koordinat laporan (merah), perkiraan lokasi laporan (oranye), dan referensi (biru). Peta membutuhkan koneksi internet.

## Penyebab dan perbaikan

Pada 2 November 2026, model D menghasilkan skor 88,42% untuk tujuh hari nol dengan H-7 median, dan 93,00% untuk delapan hari nol. Sebagian kontribusi pohon meningkat pada hujan lampau bernilai nol; model juga menggunakan indikator ketersediaan pos yang berkaitan kuat dengan label pada data latih. Ambang yang rendah bukan satu-satunya penyebab. Model D memakai resampling dan skor belum dikalibrasi terhadap frekuensi kejadian sebenarnya.

Perbaikan R1 menggunakan 37 fitur tanpa `jumlah_pos_tersedia`, kendala nonmenurun pada fitur hujan, pohon lebih dangkal, dan regularisasi lebih kuat. Tidak ada aturan `jika cerah maka negatif`, tidak ada penggantian label, dan skor tidak dipotong secara manual. R1 tanpa pembobotan dan R2 dengan bobot akar rasio kelas dibandingkan pada lima lipatan temporal. R1 dipilih dari F1 OOF (21,14% versus 12,74%), dengan ambang 0,085131. Pemilihan menggunakan F1 untuk menyeimbangkan peringatan salah dan deteksi, berbeda dari F2 pada eksperimen utama A–D.

Pada tanggal contoh, skor R1: cerah 1,19%; gerimis 2,15%; sedang 12,76%; lebat 30,11%; ekstrem 31,65%. H-7 dibuat eksplisit sebesar 0. Profil cerah/gerimis berada di bawah ambang pada 12 bulan yang diperiksa, bukan jaminan seluruh situasi cuaca cerah bebas banjir. Masukan hujan, bukan nama kategori, menentukan fitur.

## Hasil dan batasannya

Audit atas 658 observasi periode yang sama:

| Ukuran | D sebelum koreksi | R1 perbaikan |
|---|---:|---:|
| Precision | 15,00% | 27,78% |
| Recall | 60,00% | 50,00% |
| F1 | 24,00% | 35,71% |
| F2 | 37,50% | 43,10% |
| Salah positif | 102 | 39 |
| Salah negatif | 12 | 15 |

Perbaikan mengurangi 63 peringatan salah tetapi menambah tiga kejadian terlewat. Periode uji sudah dilihat saat audit; hasil R1 adalah evaluasi retrospektif, bukan validasi independen. Skor belum dikalibrasi. Purwarupa bukan layanan peringatan operasional. Hujan tiga pos, kelengkapan data, dan label rekap tetap membatasi kesimpulan.

## Reproduksi dan pemeriksaan

```bash
python train_deployment.py
python test_simulation.py
python test_revisi.py
python -m unittest test_flood_map.py
```

`train_deployment.py` melatih ulang R1/R2 dari periode latih dan menulis model aplikasi. `train_revisi.py` tetap tersedia untuk mengulang eksperimen A–D, tetapi tidak mengganti model aplikasi R1 secara otomatis. Jika dataset berubah, jalankan kembali kedua eksperimen secara sengaja dan cocokkan hasilnya dengan naskah.

- `model_deployment.json`, `metadata_deployment.json`: model aktif R1 dan ambangnya.
- `deployment_model.py`: pemuatan dan validasi sidik model aktif.
- `model_evaluasi.json`, `metadata_revisi.json`: model D eksperimen utama.
- `model_pipeline.py`: pembentukan fitur bersama; R1 memilih 37 dari 38 fitur.
- `hasil/perbaikan_deployment/`: OOF, aturan seleksi, evaluasi retrospektif, prediksi, diagnosis dan bukti pemeriksaan.
- `analisis_tambahan.py`, `hasil/ambang_bawaan_vs_oof.csv`, `hasil/seleksi_fitur*.csv`: analisis tambahan yang ada di naskah revisi (ambang 0,5 vs OOF dan seleksi fitur); tidak mengubah model aplikasi.
- `test_simulation.py`: kesamaan 658 prediksi R1, masukan nol, 60 profil/bulan, 288 perbandingan nonmenurun, kedua metode input dan warna peta.

Kuesioner telah diperbarui menjadi 17 responden yang menilai dokumentasi visual, dengan rata-rata 4,16 dari 5. Masukan tersebut digunakan untuk revisi antarmuka dalam paket ini. Perubahan belum dinilai ulang oleh responden dan tidak menjadi validasi operasional model R1.
