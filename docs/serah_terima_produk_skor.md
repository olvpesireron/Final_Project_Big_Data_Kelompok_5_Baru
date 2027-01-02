# Integrasi aturan produk dan skor TitikRintis

PR #76 berisi generator Spark MLlib, pengujian dan ringkasan aturan.
Angka 108 berasal dari laporan Colab di docs/aturan_produk.md. Baris
aturan asli belum tersedia di Gold keuangan lokal. Rekap per jenis usaha
tidak cukup untuk membangun kembali daftar semua aturan tersebut.

## Yang dikirim Developer 2

1. Kirim semua file part-*.parquet dalam folder gold_aturan_produk dari
   eksekusi #47 (boleh dalam ZIP yang diekstrak terlebih dulu), dengan
   jenis_usaha, antecedent, consequent, support, confidence, lift, n_keranjang.
   Untuk harga dan peringkat transaksi, sertakan juga gold_produk_awal.
2. Jika perlu menjalankan ulang, gunakan lingkungan Spark tim dari root repo:

       python -m pipeline.gold.rekomendasi --item data/bronze/item_transaksi --transaksi data/bronze/transaksi_pos --output data/gold/aturan_w4 --produk-awal data/gold/produk_w4

   Gunakan direktori keluaran baru. Hasil tergantung snapshot, waktu dan
   parameter. Periksa jumlah aturan per jenis, support, confidence, lift > 1.
   Catat versi data dan hasil run. Pertahankan sumber data sintetis pada demo.
3. Untuk #48, lihat docs/hki/prototipe_skor_p2.md dan
   pipeline/gold/ke_duckdb_silver.py. Konfirmasi versi skor ke tim, sertakan
   contoh kandidat beserta rumus dan hasil uji. Ini belum evaluasi baseline W4.

## Integrasi Developer 3

Hentikan Streamlit sebelum memperbarui database. Salin folder Parquet hasil
ekstraksi ke data/gold/aturan_w4 dan data/gold/produk_w4. Dari root proyek:

    python -m pipeline.gold.integrasi_produk --aturan data/gold/aturan_w4 --produk data/gold/produk_w4 --output dist/gold_p4_baru.duckdb

Jika hanya tersedia aturan, hilangkan opsi --produk. Gunakan nama keluaran
baru. Setelah membuka hasil dan mengecek tabelnya, pindahkan versi P4 lama
ke nama cadangan lalu beri nama hasil baru gold_p4_produk.duckdb di dist.
Sumber gold_p3_keuangan.duckdb tetap utuh. Jalankan ulang Streamlit.
Tanpa kedua parameter, integrator hanya menambahkan katalog simulasi
dari generator R1 dan memeriksa skor. Harga itu bukan hasil survei atau
peringkat FP-Growth. Data produk dan aturan berlaku per jenis, bukan per H3.

## Pemeriksaan hasil

- P3: 2.208 pasangan unik dari 184 sel dan 12 jenis usaha. Cek ulang skor
  dari jumlah pesaing sejenis dan total aktivitas per lingkungan k=1,
  dibatasi pada sel yang tersedia. Pemeriksaan ini menguji konsistensi rumus,
  bukan akurasi prediksi. Skor baru dengan rumus berbeda memerlukan validator baru.
- Wizard menampilkan skor dan dapat memilih jenis untuk halaman Produk dan Harga.
- Peta online dan offline memakai skor per jenis. Abu-abu berarti kosong.
- Uji lokal: python -m pytest tests/test_produk_skor.py -q
- Database hasil build berada di dist, diabaikan Git. Bagikan lewat artifact
  tim. Uji dengan Parquet asli dan hitung jumlah baris per jenis sebelum
  menyatakan hasil #47 terintegrasi.
