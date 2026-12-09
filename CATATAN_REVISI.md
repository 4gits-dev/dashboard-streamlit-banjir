# Catatan revisi draft dan aplikasi

| Masalah prioritas | Perbaikan | Bukti |
|---|---|---|
| Label mengikuti keberadaan catatan hujan | Rekap kejadian Kabupaten Bandung menjadi sumber target t+1 | 247 laporan, 106 tanggal; pemeriksaan target |
| Imputasi belum terisolasi per lipatan | Median hanya dari latih setiap lipatan | validasi_temporal.csv |
| C/D dapat kembali ke data asli | Kesalahan menghentikan proses; log komposisi kelas | log_resampling.csv |
| Uji setelah model belajar seluruh data | Model evaluasi disimpan dari latih saja | metadata dan batas waktu |
| Fitur/ambang aplikasi lintas konfigurasi | Satu model dan fungsi fitur bersama | pemeriksaan_integrasi.json |
| Skor dibandingkan dengan label hari yang salah | Tanggal pengamatan dan sasaran t+1 dibedakan | prediksi_periode_uji.csv dan app.py |
| Klaim hasil terlalu kuat | Baseline, interval blok, dan sensitivitas; pembahasan dibatasi | baseline.csv; interval_bootstrap_blok.csv |
| Dokumentasi lama dianggap bukti model baru | Gambar lama ditempatkan pada lampiran historis | Lampiran 3 draft |

Abstrak diperbarui, tetap kurang dari 250 kata. Bab III menjelaskan rancangan; Bab IV berisi hasil ulang; Bab V tetap dua butir yang menjawab rumusan masalah. Seluruh grafik model dan tabel hasil terkait diperbarui. Caption menggunakan 10 pt hitam dan teks Word menggunakan Times New Roman. Sitasi Mendeley dipertahankan, bukan diketik ulang.

Bukti pengujian berupa perhitungan yang benar-benar dijalankan dan AppTest. Tidak dibuat gambar antarmuka palsu. Dokumentasi layar aplikasi baru dan penilaian pengguna ulang belum tersedia. File Colab asli tidak diubah; salinan notebook revisi tersedia dalam paket.

## Penyederhanaan tampilan 11 Oktober 2026

Aplikasi kini hanya memiliki mode Pengujian dan Simulasi. Ringkasan menampilkan skor 0–1, probabilitas dalam persen, dan status. Skor dan probabilitas berasal dari keluaran yang sama; keduanya bukan ukuran akurasi yang berbeda. Metrik empat skenario, ambang, identitas model, serta 38 fitur tidak ditampilkan kepada pengguna. Data evaluasi tetap tersedia pada berkas hasil untuk kepentingan penelitian.

Peta satelit menggunakan lebar penuh area konten, tinggi 620 piksel, dan tombol layar penuh. Pada Pengujian, peta dapat menampilkan tanggal sasaran, semua tanggal, atau rentang tanggal; rincian laporan ditempatkan dalam panel yang dapat dibuka. Pada Simulasi, peta hanya berisi titik referensi wilayah dan tidak menandai lokasi sebagai prediksi banjir. Model, median, daftar fitur, serta ambang tidak diubah pada revisi tampilan ini.

Pembaruan ini khusus paket aplikasi. Uraian tiga mode pada dokumen skripsi versi sebelumnya belum disunting dalam tahap tampilan ini.

## Pemulihan antarmuka dan simulasi

Permintaan terakhir memulihkan kontrol yang hilang: input manual tujuh hari dan kategori cuaca dengan enam hari riwayat yang dapat diubah. Profil cuaca berasal dari aplikasi awal dan merupakan nilai skenario, bukan layanan cuaca langsung. Susunan gelap, panel kiri, kartu hasil, serta peta lebar dipulihkan; keluaran teknis tetap tidak ditampilkan.

Adaptasi ke model revisi dilakukan sebelum fungsi fitur: tujuh nilai mingguan diasumsikan sama pada ketiga pos, dengan opsi mengubah masing-masing pos. H-7 menggunakan catatan pada tanggalnya jika ada; nilai kosong tetap ditangani oleh median latih. Seluruh delapan baris bisa diperiksa atau diubah melalui panel opsional. Model, metadata, kode pembentukan fitur, dan pelatihan tetap identik dengan sebelum pemulihan UI.

Pemeriksaan dilakukan dengan AppTest dan perhitungan numerik. Tidak diklaim sebagai uji pengguna atau pemeriksaan visual di seluruh peramban.

## Penyesuaian berdasarkan lima screenshot, 12 Oktober 2026

Revisi ini menggantikan keputusan UI sebelumnya: kotak kartu dihapus, tombol merah dipulihkan, ringkasan hujan ditampilkan, ukuran peta dibatasi maksimum 1.100 × 550 piksel. Pin simulasi berubah merah ketika model berstatus waspada dan biru saat belum terindikasi; biru sebelum penghitungan diberi label tampilan awal. Seluruh pin mengikuti status regional, tanpa aturan elevasi untuk mengklaim genangan atau keamanan desa. Popup menampilkan kembali atribut spasial. Peta historis tetap menggunakan merah/oranye untuk sumber lokasi laporan dan menyediakan referensi biru yang bisa ditampilkan.

Kontrol tanggal kejadian tertentu serta tinggi maksimum dari rekap dipulihkan. Dua mode dan dua metode input simulasi tetap tersedia. Model, metadata, fitur, dan pelatihan tetap sama. Delapan uji peta memeriksa warna pin dan popup, seluruh 658 prediksi historis tetap cocok, dan kedua jalur simulasi diuji terhadap hasil inferensi.

## Perbaikan sensitivitas 12 Oktober 2026

Aplikasi aktif diganti dari D menjadi R1 hasil validasi tambahan. Perubahan ini menggantikan catatan terdahulu yang menyatakan model tetap D. R1 memakai 37 fitur tanpa indikator jumlah pos tersedia, kendala nonmenurun untuk fitur hujan, regularisasi, dan ambang F1 OOF 0,085131. Perbaikan tidak memasukkan aturan kategori cuaca otomatis negatif. H-7 ditampilkan eksplisit dan tidak diambil otomatis dari riwayat.

Hasil audit periode yang sama: FP turun 102 menjadi 39, FN naik 12 menjadi 15. Angka tersebut adalah evaluasi retrospektif, bukan validasi independen. Model serta tabel A–D tidak ditimpa. Screenshot pengguna pada draft diberi keterangan sebelum koreksi; hasil R1 dilaporkan terpisah.

## Penyesuaian dengan revisi naskah, 7 November 2026

Revisi naskah pascasidang menambahkan tiga analisis. Model aplikasi (R1), model eksperimen utama (D), fitur, median, ambang, dan kode aplikasi tidak diubah. Yang ditambahkan hanya bukti pendukung dan dokumentasi agar paket sama dengan naskah.

1. **Ambang bawaan 0,5 vs ambang OOF (Subbab 4.4.3)**: `hasil/ambang_bawaan_vs_oof.csv`, dihitung dari skor pada `hasil/prediksi_periode_uji.csv` (658 hari uji). F2 pada ambang 0,5 untuk A–D adalah 0,00 / 14,93 / 11,11 / 33,49%; pada ambang OOF 30,43 / 32,35 / 34,82 / 37,50%.
2. **Seleksi fitur sebagai analisis tambahan (Subbab 3.3.9 dan 4.3.9)**: `hasil/seleksi_fitur.csv`, `seleksi_fitur_gain_latih.csv`, `seleksi_fitur_rfe.csv`. Korelasi Spearman antarfitur tertinggi 0,865 (tidak ada pasangan ≥ 0,95). Himpunan terpilih berdasarkan F2 OOF adalah 30 fitur (F2 uji 39,09% vs 37,50% untuk 38 fitur), selisih di dalam interval bootstrap. Seluruh skenario A–D tetap memakai 38 fitur. Nilai uji himpunan lain hanya dilaporkan, bukan dasar pemilihan.
3. **Konsistensi F1 dan F2 pada R1 (Subbab 4.6.4)**: ambang R1 dari F2 OOF sama dengan ambang F1 OOF (0,085131), sehingga hasil R1 tidak berubah (precision 27,78%, recall 50,00%, F2 43,10%).

Skrip `analisis_tambahan.py` mereproduksi butir 1 dan 2; `test_analisis_tambahan.py` memeriksa angka-angka tersebut.
