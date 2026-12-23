# Integrasi TitikRintis - Progres 3

Branch: feature/r3-p3-integrasi-gold. Basis integrasi: develop commit 50fbf3c.

## Serah terima antar-developer

- R1 menghasilkan agregasi transaksi per jam di Silver
  (`streaming_omzet_jam_final_v3`). Data ini digunakan oleh R2.
- R2 menyerahkan `gold_p3_keuangan.duckdb` untuk aplikasi.
- R3 membaca Gold secara read-only. Aplikasi tidak membaca Silver.

Letakkan file DuckDB asli dari R2 di `dist/gold_p3_keuangan.duckdb`.
Adapter memilih file P3 bila tersedia, dengan fallback ke
`dist/gold_silver.duckdb` untuk pengujian lama. Fallback tidak memiliki tabel
sensitivitas. Kedua database lokal diabaikan Git.

## Pemeriksaan database

| Tabel | Baris |
| --- | ---: |
| demo_info | 1 |
| gold_cube_peluang | 26 |
| gold_rekomendasi | 2.208 |
| gold_rollup_wilayah | 429 |
| gold_sel_h3 | 184 |
| gold_sensitivitas | 96 |

Perbandingan EXCEPT ALL dua arah menunjukkan lima tabel dari versi P2
memiliki isi identik dengan P3. Tabel keuangan baru memiliki 96 baris
(12 jenis usaha, empat faktor, dua arah perubahan). Skor dan penjualan dalam
snapshot masih prototipe dan simulasi. Estimasi bukan omzet POS aktual.

## Cara mencoba

1. Jalankan `python -m streamlit run app/main.py`.
2. Login admin demo dan buka Wizard Rekomendasi. Pilih Kota Bandung, minat
   dan modal. Coba batas modal tinggi untuk memastikan lima kartu tampil.
3. Buka Kalkulator Modal dan BEP, pilih kandidat, atau gunakan tombol dari
   wizard. Hitung BEP, lihat grafik dan tiga skenario.
4. Di bawah grafik, tabel sensitivitas menampilkan delapan baris per jenis
   usaha dan kabupaten: harga, volume penjualan, sewa dan biaya variabel
   masing-masing -10%/+10%. Tabel mengambil acuan median Q dari Gold.
   Mengubah input kalkulator hanya mengubah kalkulator, bukan tabel Gold.
5. Uji peta online dengan internet dan mode Offline tanpa ubin.
6. Logout dan coba lima akun pada `docs/panduan_role_p3.md`.

## Bukti pengujian

- Uji adapter: `python -m pytest tests/test_integrasi_gold_p3.py -q`.
- Uji regresi: `python -m pytest tests/test_auth.py tests/test_roles.py tests/test_keuangan.py tests/test_keuangan_p3.py -q`.
- Streamlit AppTest: lima hasil wizard, delapan baris sensitivitas,
  login/logout lima role dan kalkulator analis hanya lihat.
- Peta online diuji dengan simulasi konektivitas berhasil dan inspeksi HTML:
  184 poligon H3. Pengambilan ubin internet di browser belum diuji.
- Peta offline diuji dengan simulasi koneksi terputus: 184 sel PyDeck,
  tanpa mapStyle/mapProvider. Uji tanpa internet fisik masih perlu dilakukan.

## Pemeriksaan paket Windows

File `app.spec` menyertakan Gold P3, launcher, konfigurasi Streamlit dan
dependensi runtime. SQLite untuk pengguna berada di luar direktori internal
PyInstaller. Skrip ZIP mengecualikan database autentikasi. Lakukan build
sesuai README dengan PyInstaller, uji EXE pada Windows bersih, lalu terbitkan
release bersama checksum. Pemeriksaan sumber dan runtime ini belum merupakan
uji EXE atau bukti bahwa paket telah diterbitkan.

## Pekerjaan yang masih menunggu R2

- #47 FP-Growth: tunggu tabel gold_aturan_produk dan aturan produk
  sebelum menu Produk dan Harga dapat menampilkan rekomendasi nyata.
- #48: tunggu skor peluang revisi dan penjelasan metode terbaru. Saat ini
  wizard masih menggunakan skor prototipe P2 yang ada pada snapshot.
- Setelah keduanya selesai, minta satu snapshot Gold final yang tetap
  menyertakan tabel sensitivitas, lalu uji ulang aplikasi dan paket Windows.
