# KONTRAK DATA BRONZE–SILVER
## Final Project Pengantar Big Data (SDT-3331)

**Proyek:** Aplikasi Rekomendasi UMKM  
**Role penyusun:** Developer 1 – Data Platform Engineer  
**Mitra koordinasi:** Developer 2 – Geo & Business Analytics Engineer  
**Wilayah studi lite:** Kota Bandung, Jawa Barat, Indonesia  
**Wilayah studi full:** Jawa Barat, Jawa Tengah, DKI Jakarta  
**Status dokumen:** Revisi W2
**Tanggal penyusunan:** 9 Desember 2026 (Bagian 1 - 10)
**Tanggal pembaruan:** 14 Desember 2026 (Bagian 11)
**Riwayat versi:**
- W1 (9 Desember 2026): Rancangan awal kontrak Bronze–Silver.
- W2 (14 Desember 2026): Pembaruan berdasarkan implementasi, validasi spasial, deduplikasi, H3, dan Data Quality.

---

## 1. Tujuan Dokumen

Dokumen ini menjadi acuan teknis pengolahan data dari lapisan Bronze menuju Silver dalam proyek Aplikasi Rekomendasi UMKM.

Kontrak ini bertujuan untuk:
1. Menyamakan struktur dan format data yang digunakan oleh Developer 1 dan Developer 2.
2. Menetapkan aturan transformasi data OpenStreetMap (OSM) dan data sintetis UMKM.
3. Menetapkan standar klasifikasi 12 jenis usaha.
4. Menetapkan aturan deduplikasi, pembersihan data, pengindeksan H3, dan pengayaan informasi wilayah.
5. Menentukan keluaran data kualitas yang dapat digunakan untuk proses analisis selanjutnya.

Kontrak ini menjadi acuan bersama agar data yang dihasilkan pipeline dapat digunakan secara konsisten oleh tahap analitik dan pengembangan aplikasi.

## 2. Arsitektur dan Alur Data

Pengolahan data menggunakan arsitektur berlapis sebagai berikut:

**Raw → Landing → Bronze → Silver → Gold**

| Lapisan | Fungsi | Format utama |
|---|---|---|
| Raw | Menyimpan data sumber OSM dan data awal | PBF, GeoJSON |
| Landing | Menyimpan hasil ekstraksi OSM dan data siap dibaca | GeoJSONSeq |
| Bronze | Menyimpan data hasil ingest tanpa transformasi bisnis yang kompleks | Parquet |
| Silver | Menyimpan data yang sudah dibersihkan, diklasifikasikan, dideduplikasi, dan diperkaya | Parquet |
| Gold | Menyimpan data agregat dan siap digunakan untuk analisis serta aplikasi | DuckDB/Parquet sesuai kebutuhan integrasi |

Seluruh proses transformasi data utama dilakukan menggunakan PySpark. Pengolahan geospasial dapat memanfaatkan GeoPandas dan pustaka H3 sesuai kebutuhan.

Data pada Bronze dipertahankan sebagai lapisan sumber hasil ingest. Proses pembersihan dan standardisasi dilakukan pada Silver agar data sumber tetap dapat ditelusuri.

## 3. Sumber Data

### 3.1 Data OpenStreetMap

Sumber data geospasial berasal dari OpenStreetMap (OSM) dalam format PBF yang diekstraksi menggunakan osmium-tool.

Wilayah pengembangan awal menggunakan Kota Bandung sebagai profil lite.

Data OSM yang digunakan terdiri atas:

| Dataset | File Landing | Deskripsi |
|---|---|---|
| Tempat usaha | `usaha.geojsonseq` | Objek OSM yang memiliki informasi tempat usaha atau fasilitas terkait |
| Bangunan | `bangunan.geojsonseq` | Data geometri bangunan |
| Jalan | `jalan.geojsonseq` | Data jaringan jalan |
| Batas administrasi | `batas.geojsonseq` | Data batas wilayah administrasi |

Setiap objek OSM sedapat mungkin mempertahankan informasi identitas objek, geometri, dan tag atau properties aslinya.

Tidak semua objek pada `usaha.geojsonseq` otomatis dianggap sebagai UMKM. Objek harus melalui proses seleksi dan klasifikasi berdasarkan tag OSM yang relevan.

### 3.2 Data Sintetis UMKM

Data sintetis UMKM dibuat menggunakan generator PySpark dan dikaitkan dengan distribusi lokasi bangunan pada wilayah studi.

Dataset awal yang dihasilkan adalah `umkm_mitra`.

Struktur data awal:

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `id_umkm` | Integer | Identitas unik UMKM sintetis |
| `nama_umkm` | String | Nama UMKM sintetis |
| `jenis_usaha` | String | Kategori usaha |
| `lat` | Double | Latitude lokasi UMKM |
| `lon` | Double | Longitude lokasi UMKM |
| `h3_8` | String | Indeks spasial H3 resolusi 8 |
| `tanggal_buka` | Date | Tanggal mulai usaha |
| `modal_awal` | Long | Modal awal usaha |
| `jumlah_bangunan` | Long | Jumlah bangunan pada sel atau area terkait |

Data sintetis digunakan untuk kebutuhan simulasi dan pengujian pipeline. Nilai modal, tanggal pembukaan, nama usaha, dan atribut sintetis lainnya merupakan data simulasi, bukan hasil survei langsung terhadap pelaku UMKM.

### 3.3 Data Transaksi Sintetis

Data transaksi dibuat untuk mensimulasikan aktivitas penjualan UMKM.

Dataset terdiri atas:

**A. `transaksi_pos`**

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `id_trx` | Long | Identitas unik transaksi |
| `id_umkm` | Integer | Identitas UMKM yang melakukan transaksi |
| `waktu_trx` | Timestamp | Waktu transaksi |
| `total` | Long | Total nilai transaksi |
| `metode_bayar` | String | Metode pembayaran |
| `h3_8` | String | Indeks H3 lokasi UMKM |
| `jenis_usaha` | String | Kategori usaha |

**B. `item_transaksi`**

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `id_item` | Long | Identitas unik item transaksi |
| `id_trx` | Long | Referensi transaksi |
| `id_umkm` | Integer | Referensi UMKM |
| `produk` | String | Nama produk atau layanan |
| `qty` | Integer | Kuantitas |
| `harga_satuan` | Long | Harga per satuan |
| `subtotal` | Long | Nilai subtotal item |

Relasi utama:

- Satu UMKM dapat memiliki banyak transaksi.
- Satu transaksi dapat memiliki banyak item transaksi.
- `id_umkm` menjadi penghubung antara `umkm_mitra` dan `transaksi_pos`.
- `id_trx` menjadi penghubung antara `transaksi_pos` dan `item_transaksi`.

## 4. Standar Klasifikasi Jenis Usaha

Data usaha OSM dan data sintetis harus menggunakan standar 12 kategori usaha berikut:

| No. | Kategori standar | Contoh tag OSM yang relevan |
|---|---|---|
| 1 | Warung makan | `amenity=restaurant`, `amenity=fast_food`, `amenity=food_court` |
| 2 | Kedai kopi | `amenity=cafe`, `cuisine=coffee_shop` |
| 3 | Toko kelontong | `shop=convenience`, `shop=general` |
| 4 | Laundry | `shop=laundry` |
| 5 | Bengkel motor | `shop=car_repair` atau tag bengkel kendaraan roda dua yang relevan |
| 6 | Konter pulsa dan aksesori HP | `shop=mobile_phone` |
| 7 | Fotokopi dan percetakan | `shop=copyshop`, `craft=printing` |
| 8 | Pangkas rambut | `shop=hairdresser`, `shop=barber` |
| 9 | Toko roti dan kue | `shop=bakery`, `shop=pastry` |
| 10 | Katering | `amenity=catering` atau tag katering yang relevan |
| 11 | Toko bangunan | `shop=doityourself`, `shop=hardware` |
| 12 | Toko pakaian | `shop=clothes` |

Ketentuan klasifikasi:

1. Klasifikasi dilakukan berdasarkan kombinasi tag OSM yang relevan.
2. Jika satu objek memiliki beberapa tag, aturan prioritas klasifikasi harus diterapkan secara konsisten.
3. Objek yang tidak dapat dipetakan ke salah satu dari 12 kategori diberi kategori `lainnya`.
4. Objek yang tidak relevan sebagai tempat usaha tidak boleh dipaksakan masuk ke salah satu kategori UMKM.
5. Pemetaan tag dapat diperbarui berdasarkan hasil pemeriksaan data aktual dan kesepakatan Developer 1 serta Developer 2.

**Catatan:** Tabel di atas merupakan pemetaan awal. Tidak semua nilai tag yang dicontohkan otomatis tepat untuk setiap kategori. Pemetaan final perlu diuji terhadap isi aktual OSM dan dikonfirmasi bersama Developer 2.

## 5. Aturan Transformasi Bronze ke Silver

### 5.1 Pembacaan Data

Data GeoJSONSeq dibaca menggunakan PySpark dengan memperhatikan struktur setiap objek GeoJSON.

Atribut minimum yang dipertahankan:
- Identitas objek OSM.
- Jenis geometri.
- Koordinat geometri.
- Properties atau tag OSM.
- Informasi sumber data.

Untuk geometri:
- Point menggunakan koordinat titik yang tersedia.
- Polygon dan multipolygon menggunakan centroid sebagai representasi titik lokasi untuk kebutuhan pengindeksan spasial.
- Geometri yang kosong, tidak valid, atau tidak dapat diproses harus dicatat sebagai masalah kualitas data.

### 5.2 Standardisasi Data

Standardisasi dilakukan untuk memastikan konsistensi atribut sebelum analisis.

Aturan yang diterapkan:
1. Nama usaha dibersihkan dari spasi berlebih.
2. Nilai kosong ditangani sesuai karakteristik kolom.
3. Nama kolom menggunakan format `snake_case`.
4. Koordinat menggunakan tipe numerik.
5. Geometri harus berada dalam sistem koordinat yang sesuai.
6. Kategori usaha menggunakan 12 kategori standar atau `lainnya`.
7. Identitas sumber OSM dipertahankan agar objek dapat ditelusuri kembali.

### 5.3 Deduplikasi Data OSM

Deduplikasi dilakukan untuk menangani kemungkinan satu tempat usaha direpresentasikan sebagai objek titik dan poligon secara bersamaan.

Aturan deduplikasi:
1. Membandingkan nama usaha yang telah dinormalisasi.
2. Menghitung jarak antarobjek berdasarkan koordinat representatif.
3. Objek dengan nama sama dan jarak maksimal 30 meter ditandai sebagai kandidat duplikat.
4. Kandidat duplikat diperiksa berdasarkan kesamaan tag, jenis usaha, dan identitas objek.
5. Satu representasi utama dipertahankan, sedangkan objek duplikat ditandai atau dikeluarkan dari hasil Silver.
6. Keputusan pemilihan representasi utama harus konsisten dan dapat ditelusuri.

Deduplikasi tidak boleh hanya berdasarkan jarak. Dua usaha berbeda dapat berada berdekatan, sehingga kesamaan nama dan atribut usaha juga harus dipertimbangkan.

### 5.4 Pengindeksan Spasial H3

Data lokasi UMKM dan objek usaha yang valid akan diberi indeks H3 pada dua resolusi:

| Resolusi | Kolom | Fungsi |
|---|---|---|
| 8 | `h3_8` | Analisis spasial tingkat lokal yang lebih detail |
| 6 | `h3_6` | Agregasi wilayah yang lebih luas |

Aturan:
1. Koordinat latitude dan longitude harus valid sebelum konversi.
2. H3 dihitung dari titik lokasi representatif.
3. `h3_8` dan `h3_6` disimpan sebagai string.
4. Indeks H3 digunakan sebagai dasar agregasi dan penghubung data spasial.
5. Data yang tidak memiliki koordinat valid tidak boleh dipaksakan memperoleh indeks H3.

### 5.5 Pengayaan Wilayah Administrasi

Data Silver diperkaya dengan informasi wilayah administrasi menggunakan batas wilayah dari dataset OSM.

Pengayaan dilakukan menggunakan spatial join dengan GeoPandas atau metode spasial lain yang sesuai.

Atribut wilayah yang direncanakan:
- `kode_wilayah`, jika tersedia pada sumber.
- `nama_kelurahan`, jika tersedia.
- `nama_kecamatan`, jika tersedia.
- `nama_kota_kabupaten`, jika tersedia.
- `nama_provinsi`, jika tersedia.

Jika informasi wilayah tidak tersedia atau objek tidak dapat dicocokkan dengan batas administrasi, nilai wilayah dicatat sebagai null dan dimasukkan ke evaluasi kualitas data.

### 5.6 Pembersihan Data Transaksi Sintetis

Data transaksi sintetis harus melalui pemeriksaan kualitas sebelum digunakan dalam analisis.

Aturan pembersihan:
1. `id_trx` harus unik pada tabel `transaksi_pos`.
2. `id_item` harus unik pada tabel `item_transaksi`.
3. `id_umkm` harus memiliki referensi yang valid pada tabel `umkm_mitra`.
4. Transaksi dengan nilai total negatif ditandai sebagai data kotor.
5. Transaksi dengan waktu di masa depan terhadap tanggal acuan validasi ditandai sebagai data kotor.
6. Duplikasi identitas transaksi ditandai untuk pemeriksaan.
7. Nilai kuantitas dan harga yang tidak valid ditandai.
8. Hubungan antara total transaksi dan jumlah subtotal item diperiksa konsistensinya.

Data yang melanggar aturan kualitas tidak langsung dihapus dari Bronze. Data tersebut dicatat dan ditangani pada proses Silver sehingga jejak sumber tetap tersedia.

Tanggal acuan untuk validasi waktu harus ditetapkan secara eksplisit pada saat pipeline dijalankan agar hasil validasi dapat direproduksi.

### 5.7 Pengayaan Wilayah Administrasi Berbasis H3

Pengayaan wilayah administratif dilakukan menggunakan data batas administrasi BIG Kota Bandung.

Sumber:
- File: `data/raw/batas_admin_desa_kelurahan_big.geojson`
- Kecamatan: 30
- Kelurahan: 151
- Nama kelurahan: `WADMKD`
- Nama kecamatan: `WADMKC`
- Nama kota/kabupaten: `WADMKK`
- Kode kelurahan: `KDEPUM`
- Kode kecamatan: `KDCPUM`

Pengolahan geometri menggunakan GeoPandas, Shapely, dan sistem koordinat proyeksi EPSG:32748 untuk perhitungan luas dalam meter persegi.

#### A. Pemetaan H3 resolusi 8

Dataset:
`data/silver/silver_wilayah_h3`

Jumlah data: 184 sel H3 res8.

Metode:
1. Membentuk poligon setiap sel H3 res8.
2. Melakukan transformasi geometri ke EPSG:32748.
3. Menghitung luas irisan poligon H3 dengan poligon kelurahan BIG.
4. Memilih kelurahan dengan luas irisan terbesar.
5. Menyimpan identitas kecamatan dan kelurahan terpilih.
6. Menghitung persentase luas irisan terhadap luas seluruh sel H3.

Struktur keluaran:
- `h3_res8`
- `h3_res6`
- `kode_kecamatan`
- `nama_kecamatan`
- `kode_kelurahan`
- `nama_kelurahan`
- `lat`
- `lon`
- `luas_irisan_m2`
- `persentase_irisan_sel`

Hasil validasi:
- 184 record.
- 184 H3 res8 unik.
- 10 H3 res6 unik.
- 30 kecamatan terwakili.
- 116 kelurahan terwakili.
- Tidak ditemukan nilai null pada kolom wajib.
- Tidak ditemukan duplikasi H3 res8.

Distribusi kualitas irisan:
- Tinggi (>=75%): 38 sel.
- Sedang (50-<75%): 86 sel.
- Rendah (25-<50%): 56 sel.
- Sangat rendah (<25%): 4 sel.

Sel dengan persentase irisan rendah tetap dipertahankan karena dapat berada pada perbatasan administrasi. Persentase irisan digunakan sebagai indikator kualitas atribusi, bukan sebagai kriteria penghapusan data.

#### B. Pemetaan H3 resolusi 6

Dataset:
`data/silver/silver_wilayah_h3_res6`

Jumlah data: 10 sel H3 res6.

Pemetaan dilakukan langsung menggunakan poligon H3 res6 terhadap batas administrasi BIG, bukan dengan mewariskan nama wilayah dari sel H3 res8.

Metode:
1. Membentuk poligon H3 res6.
2. Menghitung irisan sel dengan gabungan poligon Kota Bandung.
3. Menghitung total luas irisan setiap kecamatan berdasarkan seluruh kelurahan yang beririsan.
4. Memilih kecamatan dengan total luas irisan terbesar.
5. Memilih kelurahan dengan luas irisan terbesar di dalam kecamatan terpilih.
6. Menghitung metrik cakupan kota, dominasi kecamatan, dan dominasi kelurahan.

Struktur keluaran:
- `h3_res6`
- `kode_kecamatan`
- `nama_kecamatan`
- `kode_kelurahan`
- `nama_kelurahan`
- `lat`
- `lon`
- `luas_sel_m2`
- `luas_dalam_kota_m2`
- `luas_irisan_kecamatan_m2`
- `luas_irisan_kelurahan_m2`
- `persentase_cakupan_kota`
- `persentase_dominasi_kecamatan`
- `persentase_dominasi_kelurahan`

Definisi metrik:

1. `persentase_cakupan_kota`:
   Luas bagian sel H3 yang berada di Kota Bandung dibagi luas seluruh sel H3, dikalikan 100%.

2. `persentase_dominasi_kecamatan`:
   Total luas irisan seluruh kelurahan pada kecamatan terpilih dibagi luas bagian sel yang berada di Kota Bandung, dikalikan 100%.

3. `persentase_dominasi_kelurahan`:
   Luas irisan kelurahan terpilih dibagi luas bagian sel yang berada di Kota Bandung, dikalikan 100%.

Hasil validasi:
- 10 record.
- 10 H3 res6 unik.
- Tidak ditemukan nilai null pada kolom wajib.
- Tidak ditemukan duplikasi H3 res6.
- Seluruh persentase berada pada rentang 0-100%.

Pemetaan kecamatan dan kelurahan merupakan representasi wilayah dominan. Satu sel H3 dapat mencakup beberapa wilayah administratif sehingga tidak boleh dianggap seluruh sel berada pada satu kelurahan atau kecamatan terpilih.

#### C. Audit geometri administrasi

Dilakukan audit overlap antara poligon kelurahan BIG dan gabungan wilayah Kota Bandung.

Hasil audit pada 10 sel H3 res6:
- Overlap maksimum: sekitar 2,35 x 10^-11%.
- Sel dengan overlap lebih dari 1%: 0.
- Tidak ditemukan overlap administratif yang signifikan.

Selisih numerik yang sangat kecil diperlakukan sebagai efek presisi komputasi geometri.

#### D. Batasan penggunaan data wilayah

1. Data wilayah administratif bersumber dari batas BIG.
2. Atribusi wilayah berdasarkan luas irisan terbesar.
3. Sel H3 yang melintasi batas administratif tetap dipertahankan.
4. Nama kecamatan dan kelurahan menunjukkan wilayah dominan, bukan keseluruhan cakupan sel.
5. Data usaha OSM tidak merepresentasikan seluruh populasi UMKM Kota Bandung.
6. Agregasi H3 hanya menggambarkan objek usaha yang lolos proses seleksi dan validasi pada pipeline.

### 5.8 Dataset Gold Data Quality

Dataset:
`data/gold/gold_data_quality`

Dataset ini menyimpan hasil pemeriksaan kualitas data Silver.

Struktur aktual:
- `nama_dataset`
- `nama_pemeriksaan`
- `nilai_aktual`
- `nilai_harapan`
- `status`
- `keterangan`
- `waktu_pemeriksaan_utc`

Hasil pemeriksaan terakhir:
- 17 pemeriksaan PASS.
- 1 pemeriksaan INFO.
- 0 pemeriksaan FAIL.
- 147 catatan objek tanpa nama dikategorikan sebagai INFO.

Status PASS menunjukkan pemeriksaan memenuhi aturan yang ditetapkan. INFO menunjukkan kondisi yang perlu diketahui tetapi tidak menggagalkan validasi. FAIL menunjukkan pelanggaran terhadap aturan kualitas yang harus ditangani.


## 6. Struktur Keluaran Silver

Nama dataset dan struktur awal yang direncanakan:

| Dataset | Fungsi | Atribut utama |
|---|---|---|
| `silver_usaha` | Data usaha OSM yang telah dibersihkan | `osm_id`, `nama_usaha`, `jenis_usaha`, `lat`, `lon`, `h3_8`, `h3_6`, wilayah |
| `silver_bangunan` | Data bangunan yang telah distandardisasi | `osm_id`, `geometry`, `lat`, `lon`, atribut sumber |
| `silver_jalan` | Data jaringan jalan yang telah distandardisasi | `osm_id`, `geometry`, atribut jalan |
| `silver_batas` | Data batas administrasi yang telah distandardisasi | `osm_id`, `geometry`, atribut wilayah |
| `silver_umkm_mitra` | Data UMKM sintetis yang telah dibersihkan | atribut UMKM, `h3_8`, `h3_6`, wilayah |
| `silver_transaksi_pos` | Data transaksi yang telah dibersihkan | atribut transaksi dan referensi UMKM |
| `silver_item_transaksi` | Data rincian item transaksi yang telah dibersihkan | atribut item dan referensi transaksi |
| `silver_wilayah_h3` |	Atribusi wilayah administratif H3 res8	| Jumlah 184 |
| `silver_wilayah_h3_res6` |	Atribusi wilayah administratif H3 res6 |	Jumlah 10|

Nama dan lokasi direktori fisik Parquet ditetapkan dalam implementasi pipeline. Perubahan skema harus dikomunikasikan kepada pengembang yang menggunakan dataset tersebut.

## 7. Standar Data Quality

Kualitas data diperiksa menggunakan aturan validasi yang dapat dijalankan secara berulang.

Pemeriksaan minimum meliputi:

| No. | Aspek | Aturan pemeriksaan |
|---|---|---|
| 1 | Kelengkapan | Kolom wajib tidak boleh kosong |
| 2 | Keunikan | Identitas usaha dan transaksi diperiksa duplikasinya |
| 3 | Validitas koordinat | Latitude dan longitude harus berada pada rentang yang valid |
| 4 | Validitas kategori | Jenis usaha harus sesuai kategori standar |
| 5 | Validitas H3 | Indeks H3 harus dapat dibentuk dari koordinat valid |
| 6 | Validitas waktu | Waktu transaksi tidak boleh melewati tanggal acuan |
| 7 | Validitas nilai | Total transaksi dan kuantitas diperiksa |
| 8 | Integritas referensial | `id_umkm` dan `id_trx` harus memiliki referensi yang valid |
| 9 | Konsistensi transaksi | Total transaksi diperiksa terhadap subtotal item |
| 10 | Validitas geometri | Geometri kosong atau tidak valid dicatat |

### 7.1 Dataset gold_data_quality

Hasil pemeriksaan kualitas disimpan dalam dataset `gold_data_quality`.

Kolom yang direncanakan:

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `id_quality` | String | Identitas catatan kualitas |
| `nama_tabel` | String | Nama dataset yang diperiksa |
| `nama_kolom` | String | Kolom yang diperiksa |
| `aturan` | String | Aturan validasi |
| `jumlah_diperiksa` | Long | Jumlah baris yang diperiksa |
| `jumlah_valid` | Long | Jumlah baris yang lolos |
| `jumlah_tidak_valid` | Long | Jumlah baris yang tidak lolos |
| `persentase_valid` | Double | Persentase baris valid |
| `waktu_pemeriksaan` | Timestamp | Waktu proses pemeriksaan |

Dataset ini digunakan untuk memantau kualitas data dan memberikan informasi mengenai masalah yang ditemukan selama pipeline berjalan.

### 7.2 Label Data Kotor

Data kotor yang sengaja diinjeksi pada generator sintetis maupun yang ditemukan selama validasi harus dapat ditelusuri.

Struktur label yang digunakan:

| Kolom | Tipe Data | Deskripsi |
|---|---|---|
| `nama_tabel` | String | Nama dataset sumber |
| `id_baris` | String | Identitas baris bermasalah |
| `alasan` | String | Penyebab data ditandai kotor |
| `payload` | String | Representasi data yang bermasalah dalam format JSON |

Label disimpan pada direktori `data/label/` dan dikelola dengan skema yang konsisten agar label UMKM dan transaksi dapat digabungkan tanpa kehilangan informasi sumber.

## 8. Standar Penyimpanan dan Penamaan

1. Data hasil Bronze dan Silver disimpan dalam format Parquet.
2. Nama kolom menggunakan `snake_case`.
3. Tipe data harus konsisten dengan kontrak.
4. Setiap dataset memiliki identitas sumber atau kunci yang dapat digunakan untuk penelusuran.
5. Pipeline tidak boleh mengubah data sumber Raw dan Landing.
6. Proses penulisan ulang dataset harus dilakukan secara terkontrol.
7. Dataset berukuran besar tidak boleh dikumpulkan seluruhnya ke memori driver menggunakan `collect()` atau `toPandas()`.
8. Lokasi penyimpanan dataset harus mengikuti struktur direktori proyek.

## 9. Pembagian Tanggung Jawab

| Pihak | Tanggung jawab |
|---|---|
| Developer 1 – Data Platform Engineer | Ingest OSM, pembuatan Bronze, pembersihan dan standardisasi Silver, pengindeksan H3, pengayaan wilayah, pemeriksaan kualitas, serta pipeline data |
| Developer 2 – Geo & Business Analytics Engineer | Kebutuhan skema Gold, agregasi peluang per sel dan wilayah, analisis data, model modal dan BEP, serta pemanfaatan data spasial dan transaksi |
| Developer 3 – Application & Product Developer | Integrasi data Gold ke aplikasi, adapter penyimpanan, antarmuka, dan fitur aplikasi |

Setiap perubahan skema yang memengaruhi pengembang lain harus dikomunikasikan dan disepakati sebelum diterapkan pada pipeline utama.

## 10. Kriteria Penerimaan Data Silver

Dataset Silver dapat dinyatakan memenuhi kontrak apabila:

1. Data dapat dibaca dari hasil ingest Bronze.
2. Kolom wajib memiliki nama dan tipe data yang konsisten.
3. Klasifikasi jenis usaha menggunakan 12 kategori standar dan kategori `lainnya`.
4. Kandidat duplikat OSM ditangani menggunakan aturan nama dan jarak maksimal 30 meter.
5. Data lokasi valid memiliki indeks H3 resolusi 8 dan 6.
6. Data dapat diperkaya dengan wilayah administrasi sesuai ketersediaan batas wilayah.
7. Data transaksi telah melalui aturan pembersihan.
8. Data yang tidak valid dapat ditelusuri melalui catatan kualitas dan label data kotor.
9. Dataset hasil transformasi dapat dibaca kembali dari format Parquet.
10. Proses transformasi dapat dijalankan ulang tanpa mengubah data sumber.
11. Dataset indeks H3 res8 dan res6 memiliki hubungan parent-child yang valid.
12. Pemetaan wilayah H3 res8 dan res6 menggunakan batas administrasi BIG.
13. Setiap H3 memiliki satu representasi wilayah dominan yang konsisten.
14. Kualitas irisan wilayah dicatat melalui metrik persentase irisan.
15. Hasil pemeriksaan Data Quality tersimpan dalam gold_data_quality.
16. Dataset wilayah administratif telah melalui pemeriksaan null, duplikasi, dan audit geometri.

## 11. Implementasi dan Hasil Pengembangan Minggu Kedua

### 11.1 Implementasi Bronze OSM

Proses ingest dan transformasi data OSM telah menghasilkan empat dataset Bronze dalam format Parquet:

| Dataset | Jumlah record |
|---|---:|
| `osm_usaha` | 13.588 |
| `osm_bangunan` | 819.805 |
| `osm_jalan` | 63.585 |
| `osm_batas` | 440 |

Total data Bronze OSM yang berhasil diproses adalah 897.418 record.

### 11.2 Klasifikasi dan Deduplikasi Usaha

Dari 13.588 objek Bronze usaha, diperoleh 3.936 kandidat usaha berdasarkan pemetaan tag OSM ke 12 kategori.

Proses audit duplikasi menghasilkan:
- 888 pasangan kandidat berdasarkan nama, kategori, dan jarak maksimal 30 meter.
- 809 pasangan teridentifikasi sebagai representasi way-area.
- 809 pasangan lolos validasi lanjutan berdasarkan identitas, tag penting, dan kesesuaian geometri.
- 38 pasangan terindikasi sebagai kemungkinan cabang berbeda.
- 41 pasangan memerlukan pemeriksaan lebih lanjut.

Setelah deduplikasi, diperoleh 3.127 objek usaha.

Pada pasangan way-area yang terverifikasi, representasi area dipertahankan,
sedangkan representasi way yang berduplikasi dikeluarkan dari dataset Silver.
Atribut yang diperlukan dari representasi way tetap dapat digunakan untuk
melengkapi atribut representasi area.

### 11.3 Hasil Silver Usaha

Dataset usaha yang telah diproses disimpan dalam:

`data/silver/silver_osm_usaha_bandung_geometri_lolos`

Jumlah data: 3.127 record.

Setiap objek memiliki atribut identitas OSM, nama, kategori, tag, geometri, koordinat representatif, serta indeks H3 resolusi 8 dan 6.

### 11.4 Pengindeksan dan Agregasi H3

Pengindeksan spasial menghasilkan:

| Indikator | Hasil |
|---|---:|
| Total objek usaha | 3.127 |
| Sel H3 resolusi 8 terisi | 184 |
| Sel H3 resolusi 6 terisi | 10 |
| Total agregat res8 | 3.127 |
| Total agregat res6 | 3.127 |

Agregasi dilakukan berdasarkan indeks H3 dan kategori usaha. Sel yang tidak memiliki objek usaha tidak otomatis muncul pada tabel agregat.

### 11.5 Validasi Spasial

Validasi menggunakan batas administratif Kota Bandung dari BIG menghasilkan:
- 3.127 objek lolos validasi koordinat.
- 3.127 geometri lolos pemeriksaan geometri asli.
- 0 objek masuk audit spasial.

Hasil ini berlaku terhadap geometri dan koordinat yang tersimpan pada dataset saat validasi dilakukan. Pemeriksaan geometri dilakukan terhadap geometri asli yang disimpan dalam kolom `geometry_wkt` menggunakan operasi spasial `covers`. Dengan demikian, geometri yang seluruhnya berada di dalam atau menyentuh batas wilayah tetap dinyatakan lolos.

### 11.6 Gold Data Quality

Pemeriksaan kualitas data dilakukan terhadap dataset Silver usaha yang telah lolos validasi spasial dan geometri.

Hasil pemeriksaan terbaru:

| Status Pemeriksaan | Jumlah |
|---|---:|
| PASS | 17 |
| INFO | 1 |
| FAIL | 0 |

Pemeriksaan meliputi:

1. Kelengkapan kolom wajib.
2. Pemeriksaan nilai null.
3. Duplikasi ID OSM.
4. Validitas koordinat geografis.
5. Validitas geometri.
6. Ketersediaan indeks H3.
7. Kesesuaian H3 Resolution 8 terhadap koordinat.
8. Validitas H3 Resolution 6 sebagai parent dari H3 Resolution 8.
9. Kesesuaian kategori usaha terhadap 12 kategori yang disepakati.
10. Konsistensi jumlah record.

Sebanyak 147 objek tanpa nama dicatat sebagai INFO karena ketiadaan nama tidak otomatis menunjukkan bahwa objek tersebut tidak valid.

Hasil validasi menunjukkan tidak ditemukan kategori di luar daftar yang ditetapkan, ketidaksesuaian indeks H3 terhadap koordinat, maupun kesalahan hubungan parent H3.

Dataset hasil pemeriksaan disimpan pada:

`data/gold/gold_data_quality`

### 11.7 Status Implementasi

| Komponen | Status |
|---|---|
| Ingest dan Bronze OSM | Selesai |
| Generator UMKM sintetis | Selesai |
| Klasifikasi 12 kategori | Selesai |
| Audit dan deduplikasi usaha | Selesai |
| Silver usaha OSM | Selesai |
| Indeks H3 res8 dan res6 | Selesai |
| Agregasi usaha H3 | Selesai |
| Validasi spasial | Selesai |
| Gold Data Quality dasar | Selesai |
| Validasi kategori dan konsistensi H3 | Perlu penyempurnaan |
| Silver bangunan dan jalan berbasis H3 | Perlu pengembangan |
| Silver wilayah H3 | Perlu pengembangan |
| Integrasi transaksi Silver | Perlu konfirmasi |

### 11.8 Catatan Pengembangan Berikutnya

Pengembangan berikutnya diarahkan pada penyempurnaan validasi kualitas data, pengayaan wilayah administratif, pengolahan bangunan dan jalan, serta penyelarasan struktur Silver dengan kebutuhan agregasi dan analisis Developer 2.

---

## 12. Implementasi dan Hasil Silver Full

### 12.1 Cakupan Wilayah

Implementasi Full mencakup tiga provinsi:
- Jawa Barat
- Jawa Tengah
- DKI Jakarta

Seluruh proses transformasi menggunakan PySpark dan hasil dataset disimpan dalam format Parquet.

### 12.2 Hasil Silver Full

Dataset Silver Full yang telah dibangun:

| Dataset | Lokasi | Jumlah record |
|---|---|---:|
| Silver usaha Full | `data/silver/full/silver_usaha_full` | 31.573 |
| Silver H3 usaha Full | `data/silver/full/silver_usaha_h3_full` | 31.573 |
| Silver bangunan Full | `data/silver/full/silver_bangunan_full` | 31.756.187 |
| Silver jalan Full | `data/silver/full/silver_jalan_full` | 1.855.239 |
| Silver batas Full | `data/silver/full/silver_batas_full` | 43.367 |
| Silver hierarki administrasi Full | `data/silver/full/silver_hierarki_admin_full` | 2.396 |

Seluruh 31.573 objek usaha telah diklasifikasikan ke dalam 12 kategori usaha yang disepakati.

### 12.3 Indeks dan Agregasi H3 Full

Dataset indeks H3 usaha Full tersedia pada:

`data/silver/full/silver_indeks_h3_usaha_full`

Agregasi usaha H3 resolusi 6 tersedia pada:

`data/silver/full/silver_h3_res6_usaha_agregat_full`

Pengindeksan H3 res8 pada Silver usaha Full menghasilkan 4.419 sel unik. Agregasi H3 digunakan untuk mendukung analisis kepadatan dan karakteristik usaha berdasarkan lokasi.

### 12.4 Hierarki Wilayah Administrasi Full

Hasil audit pencocokan hierarki administrasi terdiri atas:
- 2.396 data berstatus VALID.
- 14 data berstatus PERLU_REVIEW.
- 111 data berstatus TIDAK_COCOK.

Dataset `silver_hierarki_admin_full` hanya memuat data yang lolos validasi hierarki.

Pencocokan wilayah administrasi tidak mencakup seluruh objek usaha. Keterbatasan cakupan poligon desa/kelurahan harus diperhatikan ketika menggunakan atribut administrasi. Data yang tidak cocok tidak boleh diberi nama wilayah secara paksa.

### 12.5 Agregat Omzet per Jam Berbasis H3 Full

Agregat omzet Full dibangun dari dataset transaksi Bronze:

`data/bronze/transaksi_pos`

Hasil agregasi disimpan dalam:

`data/silver/hasil_full/silver_streaming_omzet_jam_full`

Dataset dikelompokkan berdasarkan:
1. Jendela waktu satu jam.
2. Indeks H3 resolusi 8 (`h3_8`).
3. Kategori usaha (`jenis_usaha`).

Skema output:

| Kolom | Tipe | Keterangan |
|---|---|---|
| `window` | Struct | Jendela waktu agregasi |
| `window.start` | Timestamp | Awal jendela satu jam |
| `window.end` | Timestamp | Akhir jendela satu jam |
| `h3_8` | String | Indeks spasial H3 resolusi 8 |
| `jenis_usaha` | String | Kategori usaha |
| `jumlah_transaksi` | Long | Jumlah transaksi pada grup |
| `omzet` | Long | Total omzet pada grup |

Hasil validasi:

| Indikator | Hasil |
|---|---:|
| Jumlah transaksi sumber | 10.000 |
| Total omzet sumber | Rp617.714.500 |
| Jumlah grup agregat | 9.691 |
| Total transaksi hasil agregasi | 10.000 |
| Total omzet hasil agregasi | Rp617.714.500 |
| Jumlah H3 res8 terisi | 189 |
| Kunci agregat duplikat | 0 |
| Periode awal | 26 November 2026, 06.00 |
| Periode akhir | 25 Desember 2026, 21.00 |

Hasil agregasi telah dibaca kembali dari Parquet dan diperiksa kesesuaian skema, jumlah transaksi, total omzet, jumlah H3, rentang waktu, serta keunikan kunci agregat.

**Catatan:** Dataset ini merupakan agregasi batch dari transaksi Bronze Full, bukan keluaran streaming langsung. Output streaming W3 yang menggunakan data Lite merupakan artefak pengujian pipeline yang terpisah.

### 12.6 Catatan Integrasi untuk Developer 2

Dataset berikut dapat digunakan sebagai input pengembangan Gold Full:
- Silver usaha Full dan indeks H3 res8.
- Agregasi usaha H3 res6.
- Agregat omzet per jam berdasarkan H3 res8.
- Data transaksi dan item transaksi Bronze Full.
- Data UMKM mitra sintetis pada Bronze.

Ketentuan penggunaan:
1. Agregasi omzet dapat dihubungkan dengan data usaha menggunakan `h3_8` dan `jenis_usaha`.
2. Data transaksi dapat dihubungkan dengan UMKM mitra menggunakan `id_umkm`.
3. Data item transaksi dapat dihubungkan dengan transaksi menggunakan `id_trx`.
4. Jangan menganggap seluruh sel H3 transaksi harus memiliki objek usaha OSM. Data transaksi sintetis dan data usaha OSM memiliki sumber pembentukan yang berbeda.
5. Perhatikan keterbatasan pencocokan hierarki administrasi ketika membangun agregasi tingkat desa/kelurahan.
6. Jangan menyatakan audit deduplikasi way-area Full selesai sebelum audit khusus Full dilaksanakan.

### 12.7 Status Implementasi Full

| Komponen | Status |
|---|---|
| Bronze OSM Full | Selesai |
| Silver usaha Full | Selesai |
| Silver bangunan, jalan, dan batas Full | Selesai |
| Klasifikasi 12 kategori usaha | Selesai |
| Indeks H3 usaha Full res8 | Selesai |
| Agregasi usaha H3 Full res6 | Selesai |
| Audit hierarki administrasi Full | Selesai dengan data review dan tidak cocok |
| Agregat omzet per jam H3 Full | Selesai dan tervalidasi |
| Audit deduplikasi way-area khusus Full | Belum diaudit |
| Gold Cube Full | Menjadi pekerjaan Developer 2 |
