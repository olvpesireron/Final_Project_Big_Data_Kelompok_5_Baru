# Kontrak Gold 

Status: draf untuk Progres 1. Menunggu kontrak Silver resmi dari R1
(docs/kontrak_silver.md). Kolom bisa berubah lewat pull request yang
disetujui ketiga developer.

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

## Aturan aditivitas

| Ukuran | Sah dibaca bila | Alasan |
|---|---|---|
| n_pesaing | bulan = NULL | pesaing data statis (snapshot OSM), tidak punya bulan |
| n_bangunan, luas_bangunan | jenis_usaha = NULL | bangunan tidak punya jenis usaha; bila tidak, terhitung 12 kali |
| omzet, n_trx | semua tingkat | berasal dari transaksi per jam |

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
| gid | int | grouping_id(): jenis_usaha=4, kabupaten=2, bulan=1; 7 = total keseluruhan |
| n_pesaing | long | sah hanya bila bulan NULL |
| n_bangunan | long | sah hanya bila jenis_usaha NULL |
| luas_bangunan | double | sah hanya bila jenis_usaha NULL |
| omzet | double | total omzet UMKM mitra (rupiah) |
| n_trx | long | jumlah transaksi |

Sumber: Silver (tempat usaha, bangunan, omzet per jam per sel dari R1).

Cek konsistensi:
- n_pesaing pada baris gid = 7 sama dengan jumlah tempat usaha 12 jenis di Silver.
- n_bangunan pada baris gid = 7 sama dengan jumlah bangunan di Silver.
- omzet pada baris gid = 7 sama dengan total omzet di silver/omzet_jam.

## gold_rollup_wilayah

Grain: satu baris = satu wilayah pada satu tingkat (provinsi, kabupaten,
kecamatan) untuk satu jenis usaha atau semua jenis.

| Kolom | Tipe | Keterangan |
|---|---|---|
| provinsi | string | NULL = semua |
| kabupaten | string | NULL = subtotal provinsi |
| kecamatan | string | NULL = subtotal kabupaten |
| jenis_usaha | string | NULL = semua jenis |
| gid | int | grouping_id() atas (provinsi, kabupaten, kecamatan): kecamatan=0, kabupaten=1, provinsi=3, semua=7 |
| n_pesaing | long | jumlah tempat usaha pesaing |
| n_bangunan | long | sah hanya bila jenis_usaha NULL |
| luas_bangunan | double | sah hanya bila jenis_usaha NULL |
| omzet | double | total omzet UMKM mitra (rupiah) |
| n_trx | long | jumlah transaksi |

Kolom jenis_usaha ditambahkan agar halaman Pemantauan Wilayah bisa
menampilkan kepadatan per jenis usaha.

Cek konsistensi: jumlah n_pesaing seluruh kecamatan dalam satu kabupaten
(per jenis_usaha yang sama) sama dengan baris subtotal kabupaten itu.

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

- Metode orisinal (R2.3 a/b/c): diajukan ke dosen pada Progres 1.
- gold_titik_pesaing: boleh atau tidak (dosen).
- Pemetaan kategori_minat: disetujui R3.
- Nama kanonik jenis usaha ("Konter pulsa dan aksesori" vs "... HP") dan
  nama kolom H3 di umkm_mitra (h3 vs h3_8): disepakati dengan R1.
