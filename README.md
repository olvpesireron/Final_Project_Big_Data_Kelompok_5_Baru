# Final_Project_Big_Data_Kelompok_5_Baru
Final Project mata kuliah Pengantar Big Data — Kelompok 5
## Wilayah Studi

### Profil Lite
- Wilayah: Kota Bandung
- Provinsi: Jawa Barat
- Negara: Indonesia
- Tujuan: Pengembangan dan pengujian pipeline data pada lingkungan lokal.

### Profil Full
- Cakupan: Minimal tiga provinsi di Indonesia. (Jawa Barat, Jakarta, Jawa Tengah)
- Tujuan: Pengujian pipeline pada cakupan wilayah yang lebih luas dan lingkungan klaster.

### Sumber Data
- OpenStreetMap (OSM)
- Data sintetis UMKM
- Data sintetis transaksi POS

### Format Data
- Raw: PBF dan GeoJSON
- Landing: GeoJSONSeq
- Bronze dan Silver: Parquet
- Gold: DuckDB dan/atau Parquet sesuai kebutuhan integrasi.
# TitikRintis

## Rekomenhttps://github.com/olvpesireron/Final_Project_Big_Data_Kelompok_5_Baru/pull/35/conflict?name=README.md&ancestor_oid=c05f155079346f723c0e9e7eb9421268c0d54d37&base_oid=1f0162e07a41774ca7a576b78582e3ce8b8805d1&head_oid=9d1c3fc80639d24e518ab147f4944211ede3964ddasi Usaha UMKM Berbasis Big Data dan OpenStreetMap

Final Project UAS **Pengantar Big Data (SDT-3331)** - Kelompok 5, Sains Data ITSB.

> Tujuan aplikasi: membantu calon pengusaha memilih **usaha apa**, **lokasi mana**, **produk apa**, **berapa modal**, dan **kapan balik modal (BEP)**.
>
> Semua hasil aplikasi harus menampilkan: **"Perkiraan berbasis data, bukan jaminan keuntungan."**

---

## 1. Isi identitas ini dulu

| Keterangan | Isi |
| --- | --- |
| Nama aplikasi | TitikRintis |
| Kelompok | Kelompok 5 |
| Wilayah lite | `[pilih satu kota atau kabupaten]` |
| Wilayah full | `[pilih minimal tiga provinsi]` |
| Repository GitHub | `[isi link]` |
| Release aplikasi | `[isi link nanti]` |
| Video YouTube | `[isi link nanti]` |
| Dosen | Bakti Siregar, S.Si., M.Sc. |

| Developer | Role | Nama | NIM |
| --- | --- | --- | --- |
| Developer 1 | Data Platform Engineer | `[isi]` | `[isi]` |
| Developer 2 | Geo & Business Analytics Engineer | `[isi]` | `[isi]` |
| Developer 3 | Application & Product Developer | `[isi]` | `[isi]` |

---

## 2. Cara kerja proyek ini secara sederhana

```text
Data peta OSM + data transaksi sintetis + data biaya
                         |
                    Developer 1
          Bersihkan data dan beri lokasi H3
                         |
                    Developer 2
    Hitung peluang, modal, BEP, produk, rekomendasi
                         |
                    Developer 3
        Buat aplikasi peta, wizard, login, PDF, offline
```

Jadi, alurnya adalah:

1. **Developer 1** membuat data bersih.
2. **Developer 2** membuat hasil analisis/rekomendasi.
3. **Developer 3** menampilkan hasilnya menjadi aplikasi yang mudah digunakan.

Aturan penting: aplikasi Streamlit hanya boleh membaca data **Gold**, tidak boleh membaca Bronze atau Silver secara langsung.

---

## 3. Tugas setiap developer

### Developer 1 - Data Platform Engineer

Fokus Developer 1 adalah menyiapkan data.

- Mengunduh dan memotong data OpenStreetMap sesuai wilayah.
- Mengambil usaha, bangunan, jalan, dan batas wilayah dari OSM.
- Membuat data UMKM, transaksi kasir, dan isi keranjang sintetis.
- Membuat Bronze dan Silver dengan PySpark.
- Membersihkan data kotor: transaksi negatif, ID duplikat, waktu masa depan, tag/nama OSM bermasalah.
- Memberi setiap lokasi ID H3 resolusi 8 dan nama wilayah.
- Membuat streaming transaksi dengan watermark, checkpoint, dan log.
- Membuat `pipeline/run_all.py`, menjalankan Docker Spark cluster, serta mengukur minimal tiga optimasi.

**Hasil yang diberikan ke Developer 2:** data Silver yang bersih, skema data, dan dokumen `docs/kontrak_silver.md`.

### Developer 2 - Geo & Business Analytics Engineer

Fokus Developer 2 adalah menghitung peluang usaha.

- Membuat `gold_cube_peluang`: pesaing, bangunan, akses jalan, omzet, dan transaksi per sel/wilayah.
- Membuat referensi biaya untuk 12 jenis usaha dan mencantumkan sumber harga.
- Membuat perhitungan modal, laba, BEP, serta balik modal untuk skenario pesimis, realistis, optimis.
- Membuat tabel sensitivitas perubahan harga, biaya variabel, dan sewa ±10%.
- Membuat rekomendasi produk dengan FP-Growth.
- Membuat satu metode rekomendasi orisinal dan membandingkannya dengan baseline.
- Membuat `gold_rekomendasi`, GeoJSON peta, metadata, `gold.duckdb`, dan PostgreSQL.
- Membuat minimal 10 test dengan coverage Gold minimal 70%.

**Hasil yang diberikan ke Developer 3:** `gold.duckdb`, data GeoJSON peta, rumus BEP, tabel Gold, dan `docs/kontrak_gold.md`.

### Developer 3 - Application & Product Developer

Fokus Developer 3 adalah membuat aplikasi yang dipakai pengguna.

- Membuat aplikasi Streamlit.
- Membuat login lokal untuk lima role.
- Membuat wizard rekomendasi, peta peluang, produk/harga, kalkulator BEP, rencana usaha, dan pemantauan wilayah.
- Membuat peta online dan peta offline dari data vektor sendiri.
- Menyimpan rencana usaha pengguna dengan aman di SQLite.
- Membuat PDF rencana usaha.
- Membuat paket portable Windows dan satu OS lain tanpa memasang Python.
- Membuat GitHub Actions, checksum, panduan pengguna, dan uji kegunaan.

**Catatan Developer 3:** aplikasi hanya membaca data Gold dari Developer 2. Jangan mencoba mengolah jutaan baris data mentah di aplikasi.

---

## 4. Dua belas jenis usaha

| Jenis usaha | Tag pesaing OpenStreetMap |
| --- | --- |
| Warung makan | `amenity=restaurant`, `amenity=fast_food` |
| Kedai kopi | `amenity=cafe` |
| Toko kelontong | `shop=convenience`, `shop=supermarket` |
| Laundry | `shop=laundry`, `shop=dry_cleaning` |
| Bengkel motor | `shop=motorcycle`, `shop=motorcycle_repair` |
| Konter pulsa dan aksesori HP | `shop=mobile_phone` |
| Fotokopi dan percetakan | `shop=copyshop`, `craft=printer` |
| Pangkas rambut | `shop=hairdresser` |
| Toko roti dan kue | `shop=bakery`, `shop=pastry` |
| Katering | `craft=caterer` |
| Toko bangunan | `shop=hardware`, `shop=doityourself` |
| Toko pakaian | `shop=clothes` |

---

## 5. Halaman aplikasi yang harus ada

| Halaman | Isi sederhana |
| --- | --- |
| Login | Pengguna masuk sesuai role |
| Wizard Rekomendasi | Input modal, minat, wilayah, dan toleransi risiko |
| Hasil Rekomendasi | Lima rekomendasi: usaha, lokasi, skor, modal, laba, BEP |
| Peta Peluang | Sel H3, pesaing, batas wilayah, dan atribusi OSM |
| Produk dan Harga | Produk awal dan produk yang sering dibeli bersama |
| Kalkulator Modal dan BEP | Input harga/biaya/modal/penjualan + grafik |
| Rencana Usaha Saya | Simpan, bagikan, dan unduh PDF |
| Pemantauan Wilayah | Data agregat untuk Analis Dinas |
| Pipeline dan Kualitas Data | Metadata kualitas dan status pipeline |

Peta wajib menampilkan **© OpenStreetMap contributors**. Saat tidak ada internet, peta harus tetap berjalan dengan data vektor lokal dan tulisan **"Mode offline: peta tanpa latar"**. Jangan mengunduh tile peta OSM secara massal.

---

## 6. Lima role pengguna

| Role | Boleh melakukan apa? |
| --- | --- |
| Administrator | Mengelola akun, role, referensi biaya, data Gold, dan audit log |
| Calon Pengusaha | Menggunakan wizard, kalkulator, dan menyimpan rencana sendiri |
| Pendamping UMKM | Membaca/memberi catatan pada rencana yang dibagikan kepadanya |
| Analis Dinas | Melihat peta dan laporan agregat; tidak boleh melihat rencana pribadi |
| Lembaga Pembiayaan | Melihat rencana yang dibagikan dan memberi status kelayakan |

Gunakan SQLite untuk akun dan rencana usaha, hash password dengan argon2id, logout otomatis setelah 30 menit, serta kunci akun 15 menit setelah lima kali login gagal. Rencana usaha harus disaring dari database berdasarkan pemilik/penerima; tidak cukup hanya disembunyikan dari layar.

---

## 7. Folder proyek yang akan dibuat

```text
.
├── app/                    # Developer 3: Streamlit, peta, login, PDF
├── data/                   # raw, Bronze, Silver, Gold, referensi
├── docs/                   # kontrak, kebutuhan, hak akses, HKI, panduan
├── pipeline/               # Developer 1 dan 2: PySpark dan Gold
├── tests/                  # semua pengujian
├── packaging/              # paket portable
├── requirements.txt
├── docker-compose.yml
├── THIRD_PARTY_LICENSES
└── README.md
```

---

## 8. Checklist Progres 1 - Rabu, 9 Desember 2026

### Developer 1

- [ ] Repository, branch, dan wilayah lite/full ditentukan.
- [ ] `osmium-tool` terpasang dan ekstrak OSM lite dibuat.
- [ ] Usaha, bangunan, jalan, batas diekspor ke GeoJSON sequence.
- [ ] Generator `umkm_mitra` lite berjalan.
- [ ] Draf `docs/kontrak_silver.md` tersedia.

### Developer 2

- [ ] Rancangan tabel Gold: grain dan kolom.
- [ ] Usulan metode orisinal disetujui dosen.
- [ ] Penelusuran awal minimal 5 dokumen pada `docs/hki/ide_invensi.md`.
- [ ] Kerangka `biaya_usaha.csv` untuk 12 jenis usaha.

### Developer 3

- [ ] `docs/kebutuhan_aplikasi.md`: lima pertanyaan pengguna dan input wizard.
- [ ] Wireframe: wizard, peta, kalkulator, rencana usaha.
- [ ] Kerangka Streamlit dengan navigasi halaman.
- [ ] Draf lima role pada `docs/hak_akses.md`.
- [ ] GitHub Projects berisi seluruh issue proyek.

Setelah selesai, buat tag Git `progress-W1` dan unggah laporan progres satu halaman berisi target, yang selesai, yang belum selesai/alasan, hambatan, dan rencana minggu berikutnya.

---

## 9. Jadwal singkat semua progres

| Progres | Target R1 | Target R2 | Target R3 |
| --- | --- | --- | --- |
| P1 - 9 Des | OSM lite dan kontrak Silver | desain Gold dan metode | kebutuhan, wireframe, Streamlit, role |
| P2 - 16 Des | Silver, H3, wilayah, kualitas | cube, biaya, BEP, DuckDB | adapter data, peta online, login admin |
| P3 - 23 Des | streaming transaksi | BEP 3 skenario, FP-Growth, skor | wizard, kalkulator, 5 role, peta offline |
| P4 - 30 Des | full cluster dan optimasi | metode vs baseline | rencana usaha, berbagi, audit log |
| P5 - 6 Jan | pipeline lengkap | PostgreSQL, metadata, test | paket 2 OS, PDF, GitHub Actions |
| P6 - 13 Jan | optimasi dan uji laptop | evaluasi, klaim HKI | uji silang, panduan, uji kegunaan |
| Hari H - 20 Jan | demo pipeline | demo analitik/HKI | release v1.0.0 dan demo aplikasi |

---

## 10. Aturan penting sebelum rilis

- Gunakan branch masing-masing dan masuk ke `main` hanya melalui pull request yang direview.
- Setiap developer minimal membuka 4 pull request dan mereview minimal 3 pull request rekan.
- Catat library serta lisensinya di `THIRD_PARTY_LICENSES`.
- Jangan simpan kredensial atau password asli di repository.
- Jangan membaca Bronze/Silver dari aplikasi.
- Jangan mengunduh tile OSM massal untuk peta offline.
- Jangan mempublikasikan ide HKI sebelum mendapat persetujuan dosen.
- Release `v1.0.0` harus berisi paket Windows dan satu OS lain, data demo, lisensi, atribusi OSM, catatan rilis, serta checksum SHA-256.

## Release v0.1.0 — Windows Portable

TitikRintis tersedia dalam bentuk aplikasi portable untuk Windows yang dirancang agar dapat dijalankan tanpa instalasi Python maupun Apache Spark.

### Cara Menjalankan Aplikasi

1. Unduh `TitikRintis-v0.1.0-Windows.zip` melalui halaman GitHub Releases setelah paket diterbitkan.
2. Ekstrak seluruh isi file ZIP.
3. Buka folder `TitikRintis`.
4. Jalankan `TitikRintis.exe`.
5. Tunggu hingga browser membuka aplikasi pada `http://127.0.0.1:8502`.
6. Masuk dengan akun demo sesuai panduan login lima role, kemudian ganti password untuk penggunaan lokal.

### Peringatan Keamanan Windows

Aplikasi belum memiliki tanda tangan digital. Apabila Windows SmartScreen menampilkan peringatan, pastikan paket berasal dari repositori resmi dan checksum SHA-256 sesuai. Setelah diverifikasi, pilih **More info**, kemudian **Run anyway** apabila opsi tersebut tersedia.

### Penggunaan Offline

Aplikasi mendukung akses database Gold lokal, autentikasi SQLite, wizard rekomendasi, dan visualisasi sel H3 tanpa koneksi internet.

### Cara Build

Sebelum build W3, letakkan artefak terbaru `gold_p3_keuangan.duckdb`
di folder `dist/`. Paket menyertakan database tersebut agar kalkulator
dan tabel sensitivitas dapat digunakan secara offline.

```powershell
python -m pip install -r requirements-app.txt
python -m PyInstaller --noconfirm --clean --distpath release_build --workpath build_temp app.spec
python packaging/zip_dist.py
```

Hasil packaging tersedia pada folder `release/`, berupa file ZIP dan `SHA256SUMS.txt`.

### Keterbatasan

- Pengujian paket portable telah dilakukan pada laptop pengembang. Pengujian pada Windows tanpa instalasi Python masih perlu dikonfirmasi.
- Kalkulator BEP dan tabel sensitivitas tersedia dari Gold P3, dengan angka estimasi/simulasi.
- Visualisasi batas kecamatan dan titik pesaing menunggu ketersediaan data Gold.
- Permintaan ubin eksternal pada mode offline belum diverifikasi sepenuhnya.
