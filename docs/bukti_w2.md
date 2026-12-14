# BUKTI PROGRES W2 – DATA PLATFORM ENGINEER

## 1. Informasi Pengerjaan

| Komponen | Keterangan |
|---|---|
| Role | Developer 1 – Data Platform Engineer |
| Branch | `feature/r1-ingest` |
| Wilayah studi | Kota Bandung, Jawa Barat |
| Sumber data spasial | OpenStreetMap (OSM) |
| Sumber batas administrasi | BIG (Badan Informasi Geospasial) |
| Format penyimpanan | Apache Parquet |
| Pemrosesan data | Python dan PySpark |
| Indeks spasial | H3 Resolution 8 dan Resolution 6 |
| Status | Selesai – W2 |
| Tanggal finalisasi | 14 Desember 2026 |

## 2. Checklist Pengerjaan

| No. | Pekerjaan | Bukti di Repository / Dataset | Status |
|---|---|---|---|
| 1 | Penyimpanan Bronze OSM dan data sintetis ke format Parquet | `data/bronze/` | Selesai |
| 2 | Pemetaan tag OSM menjadi 12 kategori usaha | Script pipeline pemetaan usaha dan hasil Silver | Selesai |
| 3 | Identifikasi dan penanganan duplikasi objek usaha | Hasil pemeriksaan duplikasi dan dataset Silver final | Selesai |
| 4 | Pembentukan indeks H3 resolusi 8 dan 6 | Dataset Silver H3 | Selesai |
| 5 | Pemetaan nama kecamatan dan kelurahan menggunakan batas administrasi BIG | `data/silver/silver_wilayah_h3` dan `data/silver/silver_wilayah_h3_res6` | Selesai |
| 6 | Pembentukan agregasi dan indeks usaha berbasis H3 | Dataset agregasi Silver res8 dan res6 | Selesai |
| 7 | Pembentukan Gold Data Quality | `data/gold/gold_data_quality` | Selesai |
| 8 | Finalisasi kontrak Silver | `docs/kontrak_silver.md` | Selesai |

## 3. Hasil Pengolahan Data

### A. Penyimpanan Bronze OSM dan Data Sintetis

Pada W2 dilakukan penyimpanan hasil ingest OSM dan data sintetis ke dalam format Parquet pada lapisan Bronze.

Hasil penyimpanan:

| Dataset | Jumlah Record | Lokasi |
|---|---:|---|
| OSM Usaha | 13.588 | `data/bronze/osm_usaha` |
| OSM Bangunan | 819.805 | `data/bronze/osm_bangunan` |
| OSM Jalan | 63.585 | `data/bronze/osm_jalan` |
| OSM Batas | 440 | `data/bronze/osm_batas` |
| UMKM Mitra Sintetis | 500 | `data/bronze/umkm_mitra` |

Data kotor hasil pengujian tersedia pada:

- `data/label/kotor.parquet`
- Jumlah record: 3.

Seluruh dataset Bronze tersebut digunakan sebagai sumber pengolahan pada tahap berikutnya.

### B. Pemetaan Tag OSM Menjadi 12 Kategori Usaha

Objek usaha dari OpenStreetMap diproses berdasarkan tag OSM untuk mengidentifikasi kandidat usaha yang sesuai dengan kategori penelitian.

Dua belas kategori usaha yang digunakan:

1. Warung makan
2. Kedai kopi
3. Toko kelontong
4. Laundry
5. Bengkel motor
6. Konter pulsa dan aksesori HP
7. Fotokopi dan percetakan
8. Pangkas rambut
9. Toko roti dan kue
10. Katering
11. Toko bangunan
12. Toko pakaian

Hasil pemetaan:

| Keterangan | Jumlah |
|---|---:|
| Total objek usaha Bronze | 13.588 |
| Kandidat usaha hasil pemetaan | 3.936 |
| Kategori usaha | 12 |
| Record Silver final | 3.127 |

### C. Identifikasi dan Penanganan Duplikasi

Pemeriksaan duplikasi dilakukan untuk mengidentifikasi objek usaha yang berpotensi merepresentasikan lokasi usaha yang sama.

Pemeriksaan menggunakan kedekatan spasial dengan ambang jarak 30 meter, kemudian hasilnya ditinjau berdasarkan representasi objek dan kondisi lokasi.

Hasil pemeriksaan:

| Keterangan | Jumlah |
|---|---:|
| Pasangan duplikasi terdeteksi | 888 |
| Representasi way-area yang terverifikasi sebagai duplikasi | 809 |
| Kandidat yang kemungkinan merupakan cabang berbeda | 38 |
| Kandidat yang memerlukan peninjauan | 41 |
| Record pada Silver final | 3.127 |

Catatan:
- Kedekatan spasial tidak otomatis berarti dua objek merupakan duplikasi.
- Cabang usaha yang berbeda tetap dapat dipertahankan.
- Hasil akhir disimpan pada dataset Silver usaha yang telah lolos pemeriksaan geometri dan wilayah.

Lokasi dataset final:

`data/silver/silver_osm_usaha_bandung_geometri_lolos`

Hasil validasi Silver final:

| Pemeriksaan | Hasil |
|---|---:|
| Total record | 3.127 |
| ID kosong | 0 |
| Kategori kosong | 0 |
| Geometri kosong | 0 |
| ID duplikat | 0 |

Dataset final juga telah diperiksa agar objek berada di dalam batas wilayah studi Kota Bandung berdasarkan batas administrasi yang digunakan.

### D. Pembentukan Indeks H3 Resolusi 8 dan 6

Indeks spasial H3 digunakan untuk mengelompokkan objek usaha berdasarkan lokasi geografis.

Pembentukan indeks dilakukan pada resolusi 8 dan resolusi 6.

Hasil pembentukan H3:

| Dataset | Jumlah Record | Keterangan |
|---|---:|---|
| `silver_osm_usaha_h3` | 3.127 | Objek usaha dengan indeks H3 res8 dan res6 |
| `silver_h3_usaha_agregat` | 605 | Agregasi usaha berdasarkan H3 res8 |
| `silver_indeks_h3_usaha` | 184 | Indeks sel H3 res8 |
| `silver_h3_res6_usaha_agregat` | 79 | Agregasi usaha berdasarkan H3 res6 |

Validasi indeks H3:

- Jumlah objek usaha: 3.127.
- Jumlah sel H3 res8 unik: 184.
- Jumlah sel H3 res6 unik pada pemetaan wilayah: 10.
- Nilai indeks H3 tidak kosong.
- Hubungan parent-child antara H3 res8 dan res6 telah diperiksa.
- Jumlah agregasi usaha tetap konsisten dengan total objek yang diproses, yaitu 3.127.

### E. Pemetaan Nama Wilayah Menggunakan Batas Administrasi BIG

Pada W2 dilakukan pengayaan informasi wilayah menggunakan data batas administrasi dari Badan Informasi Geospasial (BIG).

Sumber data:

`data/raw/batas_admin_desa_kelurahan_big.geojson`

Informasi batas administrasi yang tersedia:

| Keterangan | Jumlah |
|---|---:|
| Kecamatan Kota Bandung | 30 |
| Kelurahan Kota Bandung | 151 |
| Total poligon administrasi | 151 |

Atribut utama yang digunakan:

| Atribut | Keterangan |
|---|---|
| `WADMKD` | Nama kelurahan |
| `WADMKC` | Nama kecamatan |
| `WADMKK` | Nama kabupaten/kota |
| `KDEPUM` | Kode kelurahan |
| `KDCPUM` | Kode kecamatan |

Perhitungan luas irisan geometri menggunakan sistem koordinat proyeksi EPSG:32748 agar pengukuran luas menggunakan satuan meter persegi.

#### 1. Pemetaan Wilayah H3 Res8

Dataset:

`data/silver/silver_wilayah_h3`

Hasil:

| Pemeriksaan | Hasil |
|---|---:|
| Jumlah sel H3 res8 | 184 |
| H3 unik | 184 |
| Kecamatan terwakili | 30 |
| Kelurahan terwakili | 116 |
| Nilai atribut wajib kosong | 0 |

Setiap sel H3 res8 dipetakan ke wilayah administrasi berdasarkan luas irisan terbesar dengan poligon kelurahan.

Distribusi persentase irisan sel:

| Kategori | Jumlah Sel |
|---|---:|
| Tinggi (>=75%) | 38 |
| Sedang (50%–<75%) | 86 |
| Rendah (25%–<50%) | 56 |
| Sangat rendah (<25%) | 4 |
| Total | 184 |

Seluruh 184 sel dipertahankan. Persentase irisan yang rendah menunjukkan kemungkinan sel H3 melintasi batas administrasi, bukan otomatis menunjukkan kesalahan pemetaan.

#### 2. Pemetaan Wilayah H3 Res6

Dataset:

`data/silver/silver_wilayah_h3_res6`

Hasil:

| Pemeriksaan | Hasil |
|---|---:|
| Jumlah sel H3 res6 | 10 |
| H3 unik | 10 |
| Nilai atribut wajib kosong | 0 |
| ID H3 duplikat | 0 |

Penentuan wilayah dilakukan dengan aturan:

- Kecamatan dipilih berdasarkan akumulasi luas irisan seluruh kelurahan yang berada dalam kecamatan tersebut.
- Kelurahan dipilih berdasarkan luas irisan terbesar di dalam kecamatan terpilih.
- Persentase cakupan kota menunjukkan bagian sel H3 yang berada di dalam wilayah Kota Bandung.
- Persentase dominasi kecamatan dan kelurahan menunjukkan proporsi wilayah terpilih terhadap bagian sel yang berada di dalam kota.

Pemetaan ini merupakan representasi wilayah dominan, bukan pernyataan bahwa seluruh area sel H3 berada dalam satu wilayah administrasi.

#### 3. Audit Geometri

Dilakukan pemeriksaan tumpang tindih poligon batas administrasi untuk memastikan konsistensi geometri.

Hasil audit:

- Rasio overlap maksimum: sekitar 2,35 × 10^-11%.
- Jumlah sel dengan overlap lebih dari 1%: 0.
- Selisih yang sangat kecil dianggap sebagai efek presisi floating point.

Dengan demikian, pemeriksaan geometri batas administrasi dinyatakan lolos berdasarkan hasil audit tersebut.

### F. Gold Data Quality

Gold Data Quality dibuat untuk menyimpan hasil pemeriksaan kualitas dataset Silver.

Lokasi:

`data/gold/gold_data_quality`

Script:

`pipeline/build_gold_data_quality.py`

Struktur kolom:

| Kolom | Keterangan |
|---|---|
| `nama_dataset` | Nama dataset yang diperiksa |
| `nama_pemeriksaan` | Jenis pemeriksaan kualitas |
| `nilai_aktual` | Hasil aktual pemeriksaan |
| `nilai_harapan` | Nilai yang diharapkan |
| `status` | Status pemeriksaan |
| `keterangan` | Penjelasan hasil pemeriksaan |
| `waktu_pemeriksaan_utc` | Waktu pemeriksaan UTC |

Hasil pemeriksaan terakhir:

| Status | Jumlah |
|---|---:|
| PASS | 17 |
| INFO | 1 |
| FAIL | 0 |

Terdapat 147 record INFO terkait nama wilayah yang belum tersedia.

Tidak ditemukan hasil pemeriksaan dengan status FAIL pada pengujian terakhir.

## 4. Finalisasi Kontrak Silver

Dokumentasi kontrak Silver diperbarui untuk mencakup hasil pengolahan W1 dan W2.

Lokasi:

`docs/kontrak_silver.md`

Cakupan dokumentasi:

1. Definisi dan struktur dataset Silver.
2. Aturan pemetaan kategori usaha.
3. Aturan penanganan duplikasi.
4. Struktur data objek usaha dan geometri.
5. Pembentukan indeks H3 resolusi 8 dan 6.
6. Aturan agregasi berdasarkan H3.
7. Pemetaan wilayah menggunakan batas administrasi BIG.
8. Aturan pemilihan wilayah dominan.
9. Pemeriksaan kualitas data.
10. Kriteria validasi dataset Silver.

Kontrak Silver dipertahankan dalam satu dokumen agar ketentuan W1 dan penambahan W2 tetap terdokumentasi secara berkesinambungan.

## 5. Lokasi Kode dan Dataset

### Script Pipeline

- `pipeline/build_silver_wilayah_h3.py`
- `pipeline/build_silver_wilayah_h3_res6.py`
- `pipeline/download_batas_admin_big.py`
- `pipeline/build_gold_data_quality.py`
- Script pipeline Bronze, Silver, H3, dan agregasi yang telah dibuat pada tahap W1 dan W2.

### Dataset Bronze

- `data/bronze/osm_usaha`
- `data/bronze/osm_bangunan`
- `data/bronze/osm_jalan`
- `data/bronze/osm_batas`
- `data/bronze/umkm_mitra`

### Dataset Silver

- `data/silver/silver_osm_usaha_bandung_geometri_lolos`
- `data/silver/silver_osm_usaha_h3`
- `data/silver/silver_h3_usaha_agregat`
- `data/silver/silver_indeks_h3_usaha`
- `data/silver/silver_h3_res6_usaha_agregat`
- `data/silver/silver_wilayah_h3`
- `data/silver/silver_wilayah_h3_res6`

### Dataset Gold

- `data/gold/gold_data_quality`

### Dokumentasi

- `docs/kontrak_silver.md`
- `docs/bukti_w1.md`
- `docs/bukti_w2.md`

## 6. Bukti Commit dan Push GitHub

Hasil finalisasi W2 telah disimpan pada branch:

`feature/r1-ingest`

Informasi commit finalisasi dokumentasi dan pipeline wilayah:

| Komponen | Keterangan |
|---|---|
| Commit | `ef1f619` |
| Pesan | `feat: finalize week 2 silver and data quality` |
| Branch | `feature/r1-ingest` |
| Status push | Berhasil |

File yang masuk pada commit tersebut:

1. `docs/kontrak_silver.md`
2. `pipeline/build_silver_wilayah_h3.py`
3. `pipeline/build_silver_wilayah_h3_res6.py`
4. `pipeline/download_batas_admin_big.py`

Repository:

`https://github.com/olvpesireron/Final_Project_Big_Data_Kelompok_5_Baru`

Catatan: Dataset Parquet disimpan secara lokal dan dikecualikan dari Git menggunakan `.gitignore`. Oleh karena itu, hasil dataset dibuktikan melalui output eksekusi dan validasi lokal, sedangkan repository menyimpan script dan dokumentasi pengerjaan.

## 7. Catatan dan Batasan

1. Data usaha OpenStreetMap merupakan objek yang berhasil diidentifikasi berdasarkan tag dan kategori yang digunakan, sehingga tidak dapat dianggap sebagai sensus lengkap seluruh UMKM di Kota Bandung.
2. Hasil deduplikasi menggunakan kedekatan spasial sebagai salah satu indikator dan tetap mempertimbangkan kemungkinan lokasi cabang yang berbeda.
3. Pemetaan nama wilayah H3 menggunakan representasi wilayah dominan berdasarkan luas irisan geometri.
4. Sel H3 yang melintasi batas administrasi tidak selalu sepenuhnya berada dalam satu kelurahan atau kecamatan.
5. Data sintetis UMKM digunakan sebagai data pengujian pipeline dan tidak merepresentasikan seluruh UMKM aktual.

## 8. Kesimpulan

Pada W2, pengerjaan Data Platform Engineer telah mencakup penyimpanan data Bronze OSM dan sintetis dalam format Parquet, pemetaan objek usaha menjadi 12 kategori, pemeriksaan duplikasi, pembentukan indeks H3 resolusi 8 dan 6, pengayaan informasi wilayah menggunakan batas administrasi BIG, pembentukan Gold Data Quality, serta finalisasi kontrak Silver.

Hasil pengolahan Silver usaha menghasilkan 3.127 record yang telah melalui pemeriksaan kelengkapan ID, kategori, geometri, dan duplikasi.

Pemetaan wilayah menghasilkan 184 sel H3 res8 dan 10 sel H3 res6. Gold Data Quality menghasilkan 17 PASS, 1 INFO, dan 0 FAIL pada pemeriksaan terakhir.

Dengan hasil tersebut, checklist pengerjaan W2 dinyatakan selesai berdasarkan hasil implementasi dan validasi yang telah dilakukan.