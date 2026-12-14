# Kontrak Gold 

Status: Revisi 2 (9 Des 2026), sudah disesuaikan dengan draf kontrak Silver W1
dari R1 (docs/kontrak_silver.md). Kolom bisa berubah lewat pull request yang
disetujui ketiga developer.

Revisi 2 (penyesuaian dengan kontrak Silver): menambah bagian "Sumber dari
Silver" (pemetaan nama kolom Silver ke Gold), mengoreksi sumber
`gold_aturan_produk` dan `gold_titik_pesaing` agar memakai nama kolom Silver yang
sebenarnya, menetapkan `gold_data_quality` sesuai kontrak Silver, dan mencatat
permintaan tambahan ke R1 yang belum ada di kontrak Silver (lihat "Permintaan ke
R1"). Tidak ada perubahan pada aturan aditivitas dan cara membangun cube, jadi
pembacaan kolom oleh R3 tidak berubah.

Revisi 1 (cube): aturan aditivitas diperketat dan cara membangun
`gold_cube_peluang` / `gold_rollup_wilayah` diubah agar tidak ada
penghitungan ganda. Perubahan ini memengaruhi pembacaan kolom oleh R3, jadi
perlu disetujui ketiga developer lewat pull request (aturan B.7).

Prinsip:
1. Tabel Gold hanya menyimpan kolom aditif. Rasio (misalnya pesaing per
   1.000 bangunan) dihitung di aplikasi.
2. Setiap ukuran punya "dimensi sah" (lihat aturan aditivitas). Ukuran
   yang dibaca di luar dimensi sahnya bernilai NULL.
3. NULL pada kolom dimensi cube/rollup berarti "semua". Pembeda yang
   dipercaya adalah kolom `gid`, bukan NULL. Wilayah yang gagal dicocokkan
   diisi teks "(tidak diketahui)", bukan NULL.
4. Nama `jenis_usaha` memakai 12 nama kanonik persis seperti di
   `config.py` (JENIS_USAHA). Jenis "lainnya" hanya ada di Silver dan
   tidak masuk Gold. Nama sel H3 selalu `h3_8` / `h3_6`.

## Sumber dari Silver

Gold hanya membaca dataset Silver (Parquet) lewat Spark, dan hanya tabel Gold
hasil agregasi yang dibawa ke DuckDB/PostgreSQL dan aplikasi. Pemetaan nama:

| Dataset Silver | Kolom yang dipakai Gold | Dipakai untuk |
|---|---|---|
| `silver_usaha` | `osm_id`, `nama_usaha`, `jenis_usaha`, `lat`, `lon`, `h3_8`, `h3_6`, wilayah | pesaing per sel dan jenis, `gold_titik_pesaing` |
| `silver_bangunan` | `osm_id`, `h3_8`, `luas_m2` (**perlu ditambah R1**) | `n_bangunan`, `luas_bangunan` |
| `silver_jalan` | `osm_id`, `kelas_jalan`, `panjang_m`, `h3_8` (**perlu ditambah R1**) | `gold_sel_jalan`, `panjang_jalan_m` |
| `silver_wilayah_sel` (**usulan, R1**) | `h3_8`, `nama_kecamatan`, `nama_kota_kabupaten`, `nama_provinsi` | `provinsi`, `kabupaten`, `kecamatan` per sel |
| `silver_batas` | `osm_id`, `geometry`, atribut wilayah | `gold_batas_wilayah` |
| `silver_umkm_mitra` | `id_umkm`, `jenis_usaha`, `h3_8`, `tanggal_buka`, `modal_awal` | estimasi penjualan sel (R2.2 langkah 3) |
| `silver_transaksi_pos` | `id_trx`, `id_umkm`, `waktu_trx`, `total`, `h3_8`, `jenis_usaha` | omzet bulanan; jenis usaha untuk item |
| `silver_item_transaksi` | `id_trx`, `produk`, `qty`, `harga_satuan` | FP-Growth, produk awal |
| `silver_omzet_jam` (**usulan, R1.3**) | `jam` (awal window), `h3_8`, `jenis_usaha`, `n_trx`, `omzet` | omzet bulanan setelah streaming jadi |

Pemetaan nama kolom wilayah:

| Silver | Gold |
|---|---|
| `nama_provinsi` | `provinsi` |
| `nama_kota_kabupaten` | `kabupaten` |
| `nama_kecamatan` | `kecamatan` |

Aturan penghubung:
1. **Silver hanya berisi baris bersih.** Total negatif, duplikat `id_trx`, waktu
   di masa depan, dan duplikat OSM dikeluarkan dari `silver_*` dan dicatat di
   `data/label/` serta `gold_data_quality`. Gold tidak menyaring ulang baris
   kotor. *(Perlu dikonfirmasi R1, lihat "Permintaan ke R1".)*
2. Wilayah yang `null` di Silver diisi teks "(tidak diketahui)" di Gold
   (prinsip 3), bukan dibuang, supaya total tetap cocok.
3. Pesaing = baris `silver_usaha` dengan `jenis_usaha` salah satu dari 12 jenis.
   Jenis "lainnya" tidak masuk Gold.
4. `jenis_usaha` item transaksi diambil dengan join `silver_item_transaksi` ke
   `silver_transaksi_pos` lewat `id_trx` (kolom `jenis_usaha` sudah ada di
   `silver_transaksi_pos`, jadi tidak perlu join ke `silver_umkm_mitra`).
5. Omzet bulanan = jumlah `total` (atau `omzet` dari `silver_omzet_jam`) per
   (`h3_8`, `jenis_usaha`, bulan `YYYY-MM`). Bulan berasal dari `waktu_trx` atau
   `jam`. Sebelum streaming R1.3 selesai (Progres 3), Gold memakai
   `silver_transaksi_pos`. Setelah itu pindah ke `silver_omzet_jam`. Skema hasil
   agregasi sama, jadi tabel Gold tidak berubah.
6. Profil lite hanya satu kota (Kota Bandung), jadi dimensi `kabupaten` di cube
   hanya punya satu nilai. Uji konsistensi cube dan rollup juga dijalankan pada
   profil full (tiga provinsi).

### Permintaan ke R1 (belum ada di kontrak Silver)

| No | Permintaan | Alasan |
|---|---|---|
| 1 | `silver_bangunan`: tambah `h3_8` dan `luas_m2` | `n_bangunan` dan `luas_bangunan` per sel tidak bisa dihitung tanpa keduanya |
| 2 | `silver_jalan`: tambah `kelas_jalan` (nilai tag highway), `panjang_m`, dan `h3_8` titik tengah ruas | `gold_sel_jalan` dan `panjang_jalan_m`. Ruas yang melintasi beberapa sel dianggap milik sel titik tengahnya (aproksimasi, dicatat di laporan) |
| 3 | Sediakan lookup sel ke wilayah `silver_wilayah_sel` (hasil trik sel unik R1.2 langkah 4) | bangunan dan jalan tidak punya kolom wilayah di kontrak Silver, sedangkan `gold_sel_h3` butuh wilayah semua sel |
| 4 | Tambah `silver_omzet_jam` (jam, `h3_8`, `jenis_usaha`, `n_trx`, `omzet`) di bagian 6 kontrak Silver | output streaming R1.3 belum tercantum |
| 5 | Konfirmasi duplikat OSM **dikeluarkan** dari `silver_usaha` (bukan hanya ditandai), dan baris kotor transaksi dikeluarkan dari `silver_*` | Gold menghitung pesaing dan omzet apa adanya |
| 6 | Samakan nama jenis usaha no. 6: kontrak Silver menulis "Konter pulsa dan aksesori HP", sedangkan `config.py`, `biaya_usaha.csv`, dan kontrak Gold memakai "Konter pulsa dan aksesori" | Gold memakai nama persis seperti `config.py` (prinsip 4) |

## Aturan aditivitas

Tiga ukuran berasal dari tiga sumber dengan dimensi berbeda:

| Sumber | Dimensi yang dimiliki | Ukuran |
|---|---|---|
| Pesaing (snapshot OSM) | jenis_usaha, kabupaten | n_pesaing |
| Bangunan (snapshot OSM) | kabupaten | n_bangunan, luas_bangunan |
| Omzet (transaksi per jam) | jenis_usaha, kabupaten, bulan | omzet, n_trx |

Ukuran hanya sah dibaca pada tingkat yang dimensinya dimiliki sumbernya:

| Ukuran | Sah dibaca bila | Alasan |
|---|---|---|
| n_pesaing | bulan = NULL | pesaing statis (snapshot OSM), tidak punya bulan |
| n_bangunan, luas_bangunan | jenis_usaha = NULL **dan** bulan = NULL | bangunan tidak punya jenis usaha maupun bulan |
| omzet, n_trx | semua tingkat | berasal dari transaksi per jam |

Di luar dimensi sahnya, nilai ukuran **diisi NULL** (bukan 0), supaya aplikasi
tidak salah membaca 0 sebagai "tidak ada".

Aturan pembuatan (wajib): **jangan menggabungkan (join) sumber-sumber di atas
sebelum agregasi.** Join sel bangunan dengan pesaing per jenis usaha membuat
satu sel muncul sekali per jenis usaha, sehingga n_bangunan dan luas_bangunan
terhitung berkali-kali (uji mini: 150 bangunan terbaca 250). Setiap sumber
harus masuk ke cube tepat satu kali lewat union (lihat bagian cube).

## gold_sel_h3

Grain: satu baris = satu sel H3 resolusi 8. Dipakai peta dan skor. Himpunan sel
adalah gabungan sel yang punya bangunan, tempat usaha, atau ruas jalan di
Silver. `h3_8` wajib unik (uji `assert`).

| Kolom | Tipe | Keterangan |
|---|---|---|
| h3_8 | string | ID sel resolusi 8 |
| h3_6 | string | sel induk resolusi 6 |
| lat, lon | double | titik tengah sel (`h3.cell_to_latlng`, dihitung dari daftar sel unik) |
| provinsi, kabupaten, kecamatan | string | dari `silver_wilayah_sel` (pencocokan sel ke poligon oleh R1); "(tidak diketahui)" bila gagal |
| n_bangunan | long | jumlah bangunan |
| luas_bangunan | double | total luas bangunan (m2) |
| panjang_jalan_m | double | total panjang jalan (m) |

## gold_sel_jalan

Grain: satu baris = (sel H3 resolusi 8, kelas jalan).

| Kolom | Tipe | Keterangan |
|---|---|---|
| h3_8 | string | ID sel |
| kelas_jalan | string | nilai tag highway (primary, residential, dst.) |
| panjang_m | double | panjang jalan kelas itu di sel (m) |

## gold_cube_peluang

Grain: satu baris = satu kombinasi (jenis_usaha, kabupaten, bulan),
termasuk baris subtotal hasil cube.

| Kolom | Tipe | Keterangan |
|---|---|---|
| jenis_usaha | string | satu dari 12 jenis, NULL = semua |
| kabupaten | string | kabupaten/kota, NULL = semua |
| bulan | string (YYYY-MM) | bulan, NULL = semua |
| gid | int | grouping_id(): jenis_usaha=4, kabupaten=2, bulan=1 (lihat tabel gid) |
| n_pesaing | long | NULL kecuali bulan = NULL |
| n_bangunan | long | NULL kecuali jenis_usaha = NULL dan bulan = NULL |
| luas_bangunan | double | NULL kecuali jenis_usaha = NULL dan bulan = NULL |
| omzet | double | total omzet UMKM mitra (rupiah) |
| n_trx | long | jumlah transaksi |

Arti gid (bit = 1 berarti dimensi itu "semua"):

| gid | jenis_usaha | kabupaten | bulan | ukuran statis yang terisi |
|---|---|---|---|---|
| 0 | konkret | konkret | konkret | (tidak ada, hanya omzet dan n_trx) |
| 1 | konkret | konkret | semua | n_pesaing |
| 2 | konkret | semua | konkret | - |
| 3 | konkret | semua | semua | n_pesaing |
| 4 | semua | konkret | konkret | - |
| 5 | semua | konkret | semua | n_pesaing, n_bangunan, luas_bangunan |
| 6 | semua | semua | konkret | - |
| 7 | semua | semua | semua | n_pesaing, n_bangunan, luas_bangunan |

Sumber: `silver_usaha` (pesaing), `silver_bangunan` (lewat `gold_sel_h3`), dan
omzet bulanan (lihat "Sumber dari Silver", aturan 5), dengan wilayah dari
`gold_sel_h3`.

### Cara membangun (union per sumber, bukan join)

1. Siapkan tiga tabel fakta dengan kolom sama (jenis_usaha, kabupaten, bulan,
   lalu lima ukuran). Ukuran yang tidak dimiliki sumber diisi 0.
   - Pesaing: (h3_8, jenis_usaha, n_pesaing), kabupaten dari `gold_sel_h3`,
     bulan = penanda "(statis)".
   - Bangunan: dari `gold_sel_h3`, jenis_usaha dan bulan = "(statis)".
   - Omzet: `silver_transaksi_pos` (atau `silver_omzet_jam` setelah Progres 3)
     diagregasi ke (h3_8, jenis_usaha, bulan YYYY-MM), kabupaten dari
     `gold_sel_h3`.
2. `unionByName` ketiganya, lalu `cube(jenis_usaha, kabupaten, bulan)`.
   Setiap baris sumber terhitung tepat sekali.
3. Buang baris yang dimensinya berisi penanda "(statis)" (itu artefak).
4. Isi NULL pada ukuran di luar dimensi sahnya memakai bit gid.

```python
S = "(statis)"
UKURAN = {"n_pesaing": "long", "n_bangunan": "long", "luas_bangunan": "double",
          "omzet": "double", "n_trx": "long"}

def lengkapi(df):
    # tambahkan ukuran yang tidak dimiliki sumber ini sebagai 0, samakan tipe
    for u, t in UKURAN.items():
        df = df.withColumn(u, (F.col(u) if u in df.columns else F.lit(0)).cast(t))
    return df.select("jenis_usaha", "kabupaten", "bulan", *UKURAN)

wil = gold_sel_h3.select("h3_8", "kabupaten")   # satu baris per h3_8 (wajib unik)

f_pes = lengkapi(pesaing_sel.join(wil, "h3_8")
                 .select("jenis_usaha", "kabupaten", F.lit(S).alias("bulan"), "n_pesaing"))
f_bgn = lengkapi(gold_sel_h3
                 .select(F.lit(S).alias("jenis_usaha"), "kabupaten", F.lit(S).alias("bulan"),
                         "n_bangunan", "luas_bangunan"))
f_omz = lengkapi(omzet_bulanan.join(wil, "h3_8")   # (h3_8, jenis_usaha, bulan, omzet, n_trx)
                 .select("jenis_usaha", "kabupaten", "bulan", "omzet", "n_trx"))

cube = (f_pes.unionByName(f_bgn).unionByName(f_omz)
        .cube("jenis_usaha", "kabupaten", "bulan")
        .agg(F.grouping_id().alias("gid"),
             *[F.sum(u).alias(u) for u in UKURAN]))

# buang artefak penanda "(statis)"
for k in ("jenis_usaha", "kabupaten", "bulan"):
    cube = cube.where(F.coalesce(F.col(k), F.lit("")) != S)

bulan_semua = (F.col("gid").bitwiseAND(1) == 1)
jenis_semua = (F.col("gid").bitwiseAND(4) == 4)
cube = (cube
        .withColumn("n_pesaing", F.when(bulan_semua, F.col("n_pesaing")))
        .withColumn("n_bangunan", F.when(bulan_semua & jenis_semua, F.col("n_bangunan")))
        .withColumn("luas_bangunan", F.when(bulan_semua & jenis_semua, F.col("luas_bangunan"))))
```

Catatan: pastikan `gold_sel_h3` unik per `h3_8` (uji `assert`), karena
`wil` dipakai untuk join satu-ke-satu. Tempat usaha jenis "lainnya" tidak
masuk Gold (sudah difilter di tabel pesaing). Sel yang gagal dicocokkan ke
wilayah memakai kabupaten "(tidak diketahui)" agar total tetap cocok.

Cek konsistensi (jadikan uji pytest):
- gid = 7: n_pesaing = jumlah tempat usaha 12 jenis di Silver.
- gid = 7: n_bangunan = jumlah bangunan di Silver; luas_bangunan = total luas.
- gid = 7: omzet = jumlah kolom `total` di `silver_transaksi_pos` (atau jumlah
  kolom `omzet` di `silver_omzet_jam`); n_trx = jumlah transaksi.
- Jumlah n_pesaing semua jenis konkret pada (kabupaten K, bulan NULL) sama
  dengan baris (jenis NULL, kabupaten K, bulan NULL).
- n_pesaing NULL pada setiap baris dengan bulan konkret; n_bangunan NULL pada
  setiap baris dengan jenis_usaha konkret atau bulan konkret.
- Tidak ada baris yang dimensinya "(statis)".

Dampak untuk R3: baca n_pesaing dari baris bulan NULL, dan n_bangunan dari
baris jenis_usaha NULL dan bulan NULL (gid 5 per kabupaten, gid 7 total).
Rasio (misalnya pesaing per 1.000 bangunan) dihitung di aplikasi, dan nilai
NULL tidak boleh diperlakukan sebagai 0.

## gold_rollup_wilayah

Grain: satu baris = satu wilayah pada satu tingkat (provinsi, kabupaten,
kecamatan) untuk satu jenis usaha atau semua jenis. Tidak ada dimensi bulan
(total seluruh periode).

| Kolom | Tipe | Keterangan |
|---|---|---|
| provinsi | string | NULL = semua |
| kabupaten | string | NULL = subtotal provinsi |
| kecamatan | string | NULL = subtotal kabupaten |
| jenis_usaha | string | NULL = semua jenis |
| gid | int | grouping_id() atas (provinsi, kabupaten, kecamatan): kecamatan=0, kabupaten=1, provinsi=3, semua=7 |
| n_pesaing | long | jumlah tempat usaha pesaing |
| n_bangunan | long | NULL kecuali jenis_usaha = NULL |
| luas_bangunan | double | NULL kecuali jenis_usaha = NULL |
| omzet | double | total omzet UMKM mitra (rupiah) |
| n_trx | long | jumlah transaksi |

Cara membangun: dua agregasi lalu `unionByName`.
- (a) per jenis usaha: `GROUP BY jenis_usaha, ROLLUP(provinsi, kabupaten, kecamatan)`
  atas tabel (sel, jenis_usaha) yang berisi pesaing dan omzet saja
  (tanpa kolom bangunan); n_bangunan dan luas_bangunan diisi NULL.
- (b) semua jenis: `ROLLUP(provinsi, kabupaten, kecamatan)` atas `gold_sel_h3`
  yang digabung dengan pesaing dan omzet yang sudah dijumlah per `h3_8`
  (satu baris per sel, jadi bangunan tidak terhitung ganda); jenis_usaha = NULL.

Karena jenis_usaha pada (a) tidak pernah "semua" di dalam agregasi itu,
nilai gid tetap 0, 1, 3, 7.

Cek konsistensi:
- Jumlah n_pesaing seluruh kecamatan dalam satu kabupaten (per jenis_usaha
  yang sama) sama dengan baris subtotal kabupaten itu.
- Baris gid = 7 dan jenis_usaha NULL: n_bangunan sama dengan gid = 7 pada
  `gold_cube_peluang`.

## gold_aturan_produk

Grain: satu baris = satu aturan asosiasi pada satu jenis usaha (FP-Growth
per jenis usaha pada item_transaksi).

| Kolom | Tipe | Keterangan |
|---|---|---|
| jenis_usaha | string | jenis usaha tempat aturan berlaku |
| antecedent | array<string> | produk yang sudah ada di keranjang |
| consequent | array<string> | produk yang ikut dibeli |
| support | double | proporsi keranjang yang memuat antecedent dan consequent |
| confidence | double | peluang consequent muncul bila antecedent ada |
| lift | double | hanya aturan lift > 1 yang disimpan |
| n_keranjang | long | jumlah keranjang yang dianalisis untuk jenis usaha itu |

Sumber: `silver_item_transaksi` digabung `silver_transaksi_pos` lewat `id_trx`
untuk mendapat `jenis_usaha` (`silver_item_transaksi` tidak punya kolom ini).
Keranjang = `collect_set(produk)` per `id_trx` (skema Silver sudah final di
kontrak Silver bagian 3.3).

Cek konsistensi: tidak ada aturan lift <= 1; support dan confidence di
antara 0 dan 1.

## gold_produk_awal

Grain: satu baris = satu produk pada satu jenis usaha (daftar produk awal).
Tabel sendiri karena grain berbeda dari aturan.

| Kolom | Tipe | Keterangan |
|---|---|---|
| jenis_usaha | string | jenis usaha |
| produk | string | nama produk |
| peringkat | int | urutan berdasarkan frekuensi (1 = paling sering) |
| frekuensi | long | jumlah keranjang yang memuat produk (dari `silver_item_transaksi`) |
| harga_rata_rata | double | dari harga_produk.csv (rupiah), cadangan `avg(harga_satuan)` bila produk belum ada di CSV |

## gold_rekomendasi

Grain: satu baris = satu pasangan (sel H3 resolusi 8, jenis usaha).
Dibaca wizard rekomendasi (R3).

| Kolom | Tipe | Keterangan |
|---|---|---|
| h3_8 | string | ID sel resolusi 8 |
| h3_6 | string | sel induk resolusi 6 |
| kecamatan, kabupaten | string | lokasi sel |
| jenis_usaha | string | jenis usaha yang direkomendasikan |
| kategori_minat | string | kuliner / jasa / ritel |
| skor | double | skor peluang (rumus mengikuti metode orisinal) |
| n_pesaing_sekitar | long | pesaing jenis itu di sel dan tetangganya |
| n_bangunan_sekitar | long | bangunan di sel dan tetangganya |
| modal_awal | long | dari biaya_usaha.csv, sudah disesuaikan faktor kabupaten (rupiah) |
| biaya_tetap | double | biaya tetap bulanan (rupiah) |
| harga | double | harga jual rata-rata per unit |
| biaya_var | double | biaya variabel per unit |
| q_realistis | double | perkiraan penjualan per bulan (unit) |
| bep_unit | double | titik impas (unit per bulan); NULL bila harga <= biaya_var |
| laba_pesimis | double | laba bulanan dengan Q x 0,7 |
| laba_realistis | double | laba bulanan dengan Q |
| laba_optimis | double | laba bulanan dengan Q x 1,2 |
| balik_modal_pesimis | double | bulan; NULL = belum balik modal |
| balik_modal_realistis | double | idem |
| balik_modal_optimis | double | idem |

Sumber: gold_sel_h3, gold_cube_peluang, perhitungan BEP (R2.2), skor
(R2.3). Kolom harga, biaya_tetap, biaya_var, q_realistis ada agar
kalkulator R3 bisa mengisi slider dari rekomendasi yang dipilih.

Filter aplikasi: modal maksimum (modal_awal), minat (kategori_minat),
wilayah (kabupaten, kecamatan).

Toleransi risiko (input wizard R3) tidak punya kolom sendiri. Aplikasi memakai
kolom skenario yang sudah ada: rendah = urut/saring dengan
`balik_modal_pesimis`, sedang = `balik_modal_realistis`, tinggi =
`balik_modal_optimis`. Usulan ini perlu disetujui R3.

Pemetaan kategori_minat (usulan, perlu disetujui R3):
- kuliner: Warung makan, Kedai kopi, Toko roti dan kue, Katering
- jasa: Laundry, Bengkel motor, Fotokopi dan percetakan, Pangkas rambut
- ritel: Toko kelontong, Konter pulsa dan aksesori, Toko bangunan, Toko pakaian

Cek konsistensi: filter modal Rp30 juta tidak pernah menampilkan
modal_awal di atas Rp30 juta; metode orisinal lebih baik dari baseline
pada minimal satu ukuran.

## gold_skor_wilayah (tentatif)

Hanya dibuat bila metode orisinal yang dipilih adalah skor multi-resolusi
(R2.3a). Grain: (tingkat, kode_wilayah, jenis_usaha) dengan tingkat =
h3_6 atau kabupaten, kolom skor dan n_sel. Kolom final menunggu keputusan
metode.

## gold_sensitivitas

Grain: satu baris = (jenis_usaha, kabupaten, variabel, perubahan).

| Kolom | Tipe | Keterangan |
|---|---|---|
| jenis_usaha | string | |
| kabupaten | string | |
| variabel | string | harga / biaya_var / sewa |
| perubahan_persen | int | -10 atau +10 |
| balik_modal_realistis | double | bulan; NULL = belum balik modal |

Disimpan sebagai tabel kecil; kalkulator di aplikasi tetap memakai fungsi
bep() sendiri untuk perhitungan interaktif.

## gold_titik_pesaing (menunggu keputusan dosen)

Aplikasi tidak boleh membaca Silver, tetapi peta wajib menampilkan titik
pesaing. Usulan: tabel Gold berisi `osm_id`, `nama` (dari `nama_usaha`),
`jenis_usaha`, `lat`, `lon`, `h3_8`, `kecamatan` (dari `nama_kecamatan`), hanya
untuk 12 jenis usaha, bersumber dari `silver_usaha`. Ini bukan agregat, jadi perlu
persetujuan dosen, terutama untuk profil full.

## gold_batas_wilayah

Grain: satu baris = satu wilayah. Kolom: nama, tingkat (provinsi /
kabupaten / kecamatan), geojson (string, poligon sudah disederhanakan).
Sumber: `silver_batas` (poligon disederhanakan dengan shapely `simplify`).

## gold_data_quality

Dibuat R1 (R1.2). Dicantumkan di sini karena dibaca halaman Pipeline dan
Kualitas Data di aplikasi. Kolom mengikuti kontrak Silver bagian 7.1 dan
dimuat apa adanya ke gold.duckdb:

| Kolom | Tipe | Keterangan |
|---|---|---|
| id_quality | string | identitas catatan kualitas |
| nama_tabel | string | dataset yang diperiksa |
| nama_kolom | string | kolom yang diperiksa |
| aturan | string | aturan validasi |
| jumlah_diperiksa | long | jumlah baris diperiksa |
| jumlah_valid | long | jumlah baris lolos |
| jumlah_tidak_valid | long | jumlah baris tidak lolos |
| persentase_valid | double | persentase baris valid |
| waktu_pemeriksaan | timestamp | waktu pemeriksaan |

## gold_metadata

Grain: satu baris = satu lapisan (bronze, silver, gold) pada satu kali
pemuatan, jadi tiga baris per pemuatan.

| Kolom | Tipe | Keterangan |
|---|---|---|
| versi_data | string | versi data Gold |
| loaded_at | timestamp | waktu pemuatan Gold; kunci cache aplikasi |
| tgl_ekstrak_osm | date | tanggal ekstrak OSM |
| lapisan | string | bronze / silver / gold |
| jumlah_baris | long | jumlah baris lapisan |
| ukuran_byte | long | ukuran lapisan |
| durasi_detik | double | jumlah durasi langkah yang menghasilkan lapisan (bronze = osm_ingest+sintetis+bronze; silver = silver+streaming_pos; gold = gold) |
| rasio_reduksi | double | ukuran bronze / ukuran lapisan ini (bronze = 1.0) |
| atribusi_osm | string | "© OpenStreetMap contributors" |

Cek konsistensi: loaded_at berubah setiap Gold dimuat ulang.

## Hal yang masih perlu diputuskan

- Metode orisinal (R2.3 a/b/c): diajukan ke dosen pada Progres 1.
- gold_titik_pesaing: boleh atau tidak (dosen).
- Pemetaan kategori_minat: disetujui R3.
- Nama kanonik jenis usaha no. 6 ("Konter pulsa dan aksesori" vs "... HP"):
  Gold mengikuti `config.py`; R1 menyesuaikan kontrak Silver atau `config.py`.
- Nama kolom H3 di `umkm_mitra`: kontrak Silver memakai `h3_8`, tetapi
  `sintetis.py` di Bronze masih menulis `h3` dan `tgl_buka` (Silver menulis
  `tanggal_buka`), dan `id_umkm` bertipe string di kode tetapi Integer di
  kontrak. R1 menyelaraskan; Gold memakai nama di kontrak Silver.
- Permintaan ke R1 no. 1 sampai 5 (bagian "Sumber dari Silver").
