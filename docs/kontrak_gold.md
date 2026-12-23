# Kontrak Gold

Status: Progres 2 (P2), revisi 22 Desember 2026 — integrasi Silver OSM
dan prototipe skor/BEP telah diuji lokal. GitHub Actions Silver Data Audit
run #7 untuk commit `95ff5b9` berstatus success (bukti tangkapan layar).
Review PR #36, persetujuan metode oleh dosen, dan serah terima artifact
terbaru masih menunggu tindak lanjut.

Data usaha dan wilayah memakai Silver OSM dari R1. Referensi biaya
12 jenis usaha menggunakan acuan daring dan estimasi terdokumentasi.
Skor 0–100 merupakan prototipe OSM; estimasi Q, laba, dan balik modal
adalah simulasi kapasitas. Bangunan, jalan dan transaksi POS belum tersedia.
Jangan memperlakukan skor atau proyeksi sebagai hasil survei atau prediksi
yang tervalidasi.

Bagian kontrak tabel di bawah menjelaskan skema target. Bagian "Revisi
P2 — integrasi Silver OSM dan prototipe skor" di akhir dokumen menjelaskan
implementasi P2 yang benar-benar ada.

Kontrak tabel tetap menjadi acuan integrasi R2 dan R3.
Perubahan skema harus disetujui ketiga developer melalui
pull request.

Revisi 1 (cube): aturan aditivitas diperketat dan cara membangun
`gold_cube_peluang` / `gold_rollup_wilayah` diubah agar tidak ada
penghitungan ganda. Perubahan ini memengaruhi pembacaan kolom oleh R3, jadi
perlu disetujui ketiga developer lewat pull request (aturan B.7).

Prinsip:
1. Ukuran agregasi pada cube dan rollup hanya menyimpan kolom aditif. Rasio (misalnya pesaing per
   1.000 bangunan) dihitung di aplikasi.
2. Setiap ukuran punya "dimensi sah" (lihat aturan aditivitas). Ukuran
   yang dibaca di luar dimensi sahnya bernilai NULL.
3. NULL pada kolom dimensi cube/rollup berarti "semua". Pembeda yang
   dipercaya adalah kolom `gid`, bukan NULL. Wilayah yang gagal dicocokkan
   diisi teks "(tidak diketahui)", bukan NULL.
4. Nama `jenis_usaha` memakai 12 nama kanonik persis seperti di
   `config.py` (JENIS_USAHA). Jenis "lainnya" hanya ada di Silver dan
   tidak masuk Gold. Nama sel H3 selalu `h3_8` / `h3_6`.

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

Grain: satu baris = satu sel H3 resolusi 8. Dipakai peta dan skor.

| Kolom | Tipe | Keterangan |
|---|---|---|
| h3_8 | string | ID sel resolusi 8 |
| h3_6 | string | sel induk resolusi 6 |
| lat, lon | double | titik tengah sel |
| provinsi, kabupaten, kecamatan | string | dari pencocokan sel ke poligon (R1) |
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

Sumber: Silver (tempat usaha, bangunan, omzet per jam per sel dari R1), lewat
`gold_sel_h3` dan tabel pesaing per sel.

### Cara membangun (union per sumber, bukan join)

1. Siapkan tiga tabel fakta dengan kolom sama (jenis_usaha, kabupaten, bulan,
   lalu lima ukuran). Ukuran yang tidak dimiliki sumber diisi 0.
   - Pesaing: (h3_8, jenis_usaha, n_pesaing), kabupaten dari `gold_sel_h3`,
     bulan = penanda "(statis)".
   - Bangunan: dari `gold_sel_h3`, jenis_usaha dan bulan = "(statis)".
   - Omzet: omzet_jam diagregasi ke (h3_8, jenis_usaha, bulan YYYY-MM),
     kabupaten dari `gold_sel_h3`.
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
- gid = 7: omzet = total omzet di silver/omzet_jam; n_trx = total transaksi.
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

Sumber: item_transaksi digabung transaksi_pos dan umkm_mitra untuk
mendapat jenis_usaha (item_transaksi sendiri tidak punya kolom ini).
Skema item_transaksi menunggu R1.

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
| frekuensi | long | jumlah keranjang yang memuat produk |
| harga_rata_rata | double | dari harga_produk.csv (rupiah) |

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
| skor | double | skor peluang (P2: proksi aktivitas dan kompetisi OSM 0–100, prototipe belum disetujui) |
| n_pesaing_sekitar | long | jumlah pesaing jenis itu dalam sel dan tetangga H3 k=1 yang tercakup Silver; non-aditif antar sel |
| n_bangunan_sekitar | long | bangunan di sel dan tetangganya |
| modal_awal | long | rupiah; P2: jumlah empat komponen modal dari CSV acuan Bandung, belum menerapkan faktor lintas kabupaten |
| biaya_tetap | double | biaya tetap bulanan (rupiah) |
| harga | double | harga jual rata-rata per unit |
| biaya_var | double | biaya variabel per unit |
| q_realistis | double | perkiraan penjualan per bulan (unit per jenis); P2: skenario kapasitas, belum berbasis omzet POS |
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
metode. Tabel ini belum dibentuk pada P2; draf ide invensi W1 mengusulkan
komponen aditif untuk perhitungan skor saat kueri. Skema akhir harus direview
bersama, bukan dianggap sudah disetujui.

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
pesaing. Usulan: tabel Gold berisi osm_id, nama, jenis_usaha, lat, lon,
h3_8, kecamatan, hanya untuk 12 jenis usaha. Ini bukan agregat, jadi perlu
persetujuan dosen, terutama untuk profil full.

## gold_batas_wilayah

Grain: satu baris = satu wilayah. Kolom: nama, tingkat (provinsi /
kabupaten / kecamatan), geojson (string, poligon sudah disederhanakan).

## gold_data_quality

Dibuat R1 (R1.2). Dicantumkan di sini karena dibaca halaman Pipeline dan
Kualitas Data di aplikasi. Kolom mengikuti kontrak Silver.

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

- Metode orisinal: usulan W1 adalah R2.3(a) multi-resolusi, dengan unsur (c) sebagai klaim turunan. Status persetujuan dosen belum dikonfirmasi.
- gold_titik_pesaing: boleh atau tidak (dosen).
- Pemetaan kategori_minat: disetujui R3.
- Nama kanonik jenis usaha ("Konter pulsa dan aksesori" vs "... HP") dan
  nama kolom H3 di umkm_mitra (h3 vs h3_8): disepakati dengan R1.

## Revisi P2 — demo awal (arsip, usulan belum disetujui)
Generator `python -m pipeline.gold.ke_duckdb` membaca biaya_usaha_demo.csv dan membuat gold.duckdb. Tabel demo_info menandai simulasi. Tersedia gold_sel_h3, gold_rekomendasi, gold_cube_peluang, gold_rollup_wilayah. Tiga sel H3 valid di sekitar Bandung, nama kecamatan fiktif, angka bangunan/pesaing/penjualan simulasi. Skor sementara bangunan/(1+pesaing), ukuran sekitar hanya sel sendiri, bukan metode HKI final. Q adalah asumsi. Nama konter mengikuti config Week 1 (tanpa HP); issue #26 perlu diselaraskan. Tabel produk, jalan, batas, titik pesaing, metadata dan kualitas belum disediakan. Aplikasi harus menampilkan label simulasi dan tidak mengklaim hasil sebagai rekomendasi nyata. Generator menolak menimpa database yang sudah ada. Uji read-only dilakukan saat generator dijalankan. SQL demo bukan pengganti pipeline Spark #26.

## Revisi P2 — integrasi Silver OSM dan prototipe skor (22 Desember 2026)

### 1. Sumber, generator, dan versi

- Branch pengembangan: `feature/r2-gold-p2`; PR #36 masih menunggu review.
- Commit revisi biaya: `d3e4921`. Commit prototipe skor dan skenario: `95ff5b9`.
- Script aktif: `pipeline/gold/ke_duckdb_silver.py`.
- Workflow `.github/workflows/dev2-silver.yml` mengunduh Parquet Silver R1,
  membentuk DuckDB dan mengunggah artifact `gold-duckdb-silver`.
- Run #7 (commit `95ff5b9`) terlihat hijau/success. Pemeriksaan log ranah
  GitHub dan unduhan artifact terbaru menjadi langkah serah terima; angka
  hasil rinci di bawah berasal dari pengujian lokal snapshot Silver P2.
- `data/referensi/biaya_usaha_demo.csv` adalah masukan default generator P2.
  File `data/referensi/biaya_usaha.csv` adalah nama referensi yang diminta
  soal; sinkronkan dengan versi CSV revisi yang sama sebelum review PR.
  Pertahankan nama demo untuk kompatibilitas workflow yang sudah berjalan.
  Migrasi ke satu file kanonik dilakukan setelah kesepakatan tim.
- Referensi biaya revisi berisi 12 jenis usaha × 11 komponen (132 baris);
  setiap baris punya tautan sumber dan keterangan acuan, contoh, atau
  asumsi. Sebanyak 59 nominal berubah dari versi demo sebelumnya.
  Angka belum menjadi hasil survei langsung atau validasi harga aktual
  untuk semua usaha, dan faktor wilayah selain Kota Bandung belum tersedia.

### 2. Tabel yang tersedia saat ini

| Tabel | Status P2 revisi |
|---|---|
| `demo_info` | Flag simulasi dan catatan sumber/keterbatasan |
| `gold_sel_h3` | 184 sel H3 asli, koordinat dan wilayah; bangunan/jalan NULL |
| `gold_rekomendasi` | 2.208 kandidat, skor, pesaing sekitar, biaya, Q simulasi, BEP, laba/3 skenario |
| `gold_cube_peluang` | Agregasi pesaing OSM per kabupaten dan jenis; POS/bangunan NULL |
| `gold_rollup_wilayah` | Agregasi pesaing per tingkat administratif dan jenis; POS/bangunan NULL |

Lima tabel tersebut memiliki nama, urutan, dan tipe kolom yang sama
dengan Gold Silver sebelumnya. Tabel target lain (antara lain jalan,
batas wilayah, aturan produk, skor wilayah multi-resolusi, sensitivitas,
metadata, kualitas data dan titik pesaing) tidak dibentuk oleh generator
P2 ini. Penambahan tabel tetap melalui review kontrak.

### 3. Skor peluang sementara

Cakupan adalah sel H3 resolusi 8 Kota Bandung yang tersedia pada Silver.
Untuk setiap sel `i` dan jenis usaha `j`:

- `N(i)` = `grid_disk(i, 1)` yang diiris dengan himpunan sel Silver.
- `A(i)` = rata-rata jumlah semua usaha OSM per sel dalam `N(i)`.
- `C(i,j)` = rata-rata jumlah usaha OSM jenis `j` per sel dalam `N(i)`.
- `M` = maksimum `ln(1 + A(i))` atas seluruh sel dalam snapshot.
- Jika `M > 0`, skor = `100 × ln(1 + A(i)) / M / (1 + C(i,j))`;
  jika `M = 0`, skor = 0.

Skor berada dalam rentang 0–100. Aktivitas OSM merupakan proksi aktivitas
komersial terpetakan, bukan jumlah penduduk, pembeli atau omzet. Tetangga
di luar cakupan tidak dianggap sebagai lokasi dengan nol usaha.
Rumus sementara belum memasukkan bangunan, akses jalan, bobot jarak, POS
atau kueri skor antar resolusi. Dokumen teknis lebih lengkap:
[`hki/prototipe_skor_p2.md`](hki/prototipe_skor_p2.md).

**Peringatan aditivitas:** `n_pesaing_sekitar` sekarang mencakup sel dan
tetangga (sesuai target kontrak), bukan hanya sel sendiri seperti versi
sebelumnya. Jangan menjumlahkannya lintas sel. Cube dan rollup menggunakan
fakta jumlah pesaing per sel sendiri sehingga setiap usaha dihitung
tepat satu kali. Ini menjaga total OSM 3.127.

### 4. Proyeksi penjualan dan model keuangan

Q realistis adalah simulasi, bukan prediksi berdasarkan omzet per jam.
Asumsi: 26 hari operasi/bulan dan utilisasi skenario 40%–100% mengacu ke
skor. Formula `Q = round(kapasitas_harian × 26 × (0,4 + 0,6 × skor/100))`.
Jika aktivitas OSM di lingkungan sel tercatat nol, Q pada skenario ini
diatur nol (bukan klaim permintaan aktual nol).

Kapasitas dan unit yang dipakai, sejalan dengan produk contoh pada CSV:

| Jenis usaha | Kapasitas harian skenario | Unit harga/HPP dan Q |
|---|---:|---|
| Warung makan | 60 | porsi |
| Kedai kopi | 40 | gelas |
| Toko kelontong | 30 | kg beras |
| Laundry | 40 | kg cucian |
| Bengkel motor | 8 | servis + oli |
| Konter pulsa dan aksesori | 30 | transaksi pulsa nominal Rp25.000 |
| Fotokopi dan percetakan | 500 | lembar A4 |
| Pangkas rambut | 15 | layanan potong rambut |
| Toko roti dan kue | 75 | pcs roti |
| Katering | 60 | porsi |
| Toko bangunan | 10 | sak semen 50 kg |
| Toko pakaian | 6 | pcs pakaian |

Semua kapasitas merupakan asumsi acuan skenario yang perlu diuji, bukan
angka hasil survei. Unit produk contoh tidak mewakili seluruh bauran
produk usaha. Jangan menjumlahkan Q antarjenis yang satuannya berbeda.

Fungsi `pipeline/gold/keuangan.py` dipakai kembali untuk tiga skenario:
pesimis (Q × 0,7), realistis (Q), optimis (Q × 1,2).
BEP unit per bulan = biaya tetap / (harga − biaya variabel).
Laba bulanan = (harga − biaya variabel) × Q skenario − biaya tetap.
Lama balik modal (bulan) = modal awal / laba positif; jika laba ≤ 0,
simpan NULL dan tampilkan "belum balik modal". Jangan menaikkan Q secara
artifisial agar selalu mencapai BEP. Nilai proyeksi bukan omzet aktual
dan tidak dimasukkan ke `omzet` atau `n_trx` pada cube/rollup.

### 5. Validasi snapshot P2

| Pemeriksaan | Hasil uji lokal |
|---|---:|
| File Parquet Silver yang diaudit sebelumnya | 15 |
| Sel H3 resolusi 8 unik | 184 |
| Jenis usaha | 12 |
| Tempat usaha OSM | 3.127 |
| Kandidat rekomendasi unik | 2.208 |
| Total pesaing pada cube (gid=7) | 3.127 |
| Total pesaing pada rollup (gid=7, jenis_usaha NULL) | 3.127 |
| Skor, Q simulasi, BEP, laba realistis terisi | 2.208 masing-masing |
| Balik modal realistis terisi (laba positif) | 331 |
| Balik modal realistis NULL (laba tidak positif) | 1.877 |

Generator memeriksa konsistensi agregat res8/res6, jumlah dan keunikan
pasangan H3/jenis, nilai skor, BEP, laba tiga skenario, NULL jika belum
balik modal, serta NULL untuk data sumber yang tidak tersedia. File
divalidasi ulang dalam mode read-only sebelum diterbitkan. Uji lokal
menghasilkan `SILVER GOLD VALIDATION SUCCESS`.
Skema lima tabel juga dibandingkan dengan database versi sebelumnya.

Hasil tersebut membuktikan integritas snapshot dan rumus, **bukan**
kualitas prediksi atau keunggulan metode terhadap baseline. Total
2.208 adalah ruang kandidat (184 × 12), bukan jumlah usaha aktual.

### 6. Panduan integrasi R3 (saat artifact diserahkan)

Unduh artifact dari run workflow terbaru, ekstrak dan buka secara read-only:

```python
import duckdb
con = duckdb.connect("gold_silver.duckdb", read_only=True)
```

- Peta sel: `gold_sel_h3`; peta skor per usaha dan wizard: `gold_rekomendasi`.
- Filter modal menggunakan `modal_awal <= modal_maksimum`; filter minat
  dan wilayah sebelum memilih kandidat, urutkan skor menurun dengan
  tie-break `h3_8, jenis_usaha` agar hasil stabil.
- Gunakan `gold_cube_peluang`/`gold_rollup_wilayah` untuk agregat pesaing.
  Jangan menjumlahkan `n_pesaing_sekitar` dari tabel rekomendasi.
- Baca `demo_info`; tampilkan label "Skor prototipe berbasis OSM" dan
  "Estimasi penjualan dan laba (simulasi)", serta unit sesuai jenis.
- Tangani NULL sebagai belum tersedia; untuk lama balik modal NULL
  dengan laba tidak positif tampilkan "belum balik modal".
- Atribusi data peta/usaha: © OpenStreetMap contributors.
- File terbaru belum diserahkan menurut status percakapan saat revisi;
  verifikasi artifact terbaru sebelum handoff.

### 7. Pekerjaan lanjutan dan keputusan

- Review dan rapikan CSV acuan/estimasi; survei nominal aktual yang perlu
  divalidasi, samakan nama kanonik referensi dalam PR.
- Persetujuan metode R2.3(a) dengan analisis sel tetangga telah diberikan oleh Pak Bakti Siregar pada 23 Desember 2026 melalui WhatsApp. Evaluasi terhadap baseline masih perlu dilakukan.
- Lengkapi bangunan, jalan, POS dan FP-Growth bersama R1; ganti Q simulasi
  dengan estimasi berbasis data POS saat tersedia.
- Implementasikan ringkasan aditif res6/kabupaten, sensitivitas, evaluasi
  metode vs baseline (pengulangan tiga kali), metadata dan uji lengkap
  sesuai kontrak serta jadwal progres berikutnya.
- Review PR #36 oleh tim; jangan menandai persetujuan atau merge selesai
  sebelum benar-benar dilakukan.
