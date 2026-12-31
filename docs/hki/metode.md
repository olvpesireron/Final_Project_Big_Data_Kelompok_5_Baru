# TitikRintis — Draf metode orisinal rekomendasi peluang usaha

> **Draf final untuk review tim (Progres 4, Issue #70; 31 Desember 2026).** Simpan pada repository privat.
> Dokumen ini untuk review sebelum presentasi, bukan naskah klaim HKI final.

| Atribut | Keterangan |
|---|---|
| Metode yang dipilih | R2.3(a): skor peluang usaha multi-resolusi berbasis H3; analisis sel tetangga sebagai pengembangan tambahan |
| Persetujuan | Pak Bakti Siregar, 23 Desember 2026, melalui WhatsApp: metode boleh dilanjutkan |
| Acuan kode | Snapshot `develop` commit `9fc7e8b2e9ee61b31f5727767114493cb0d29902`, ditambah perubahan #78, #79 (`f1fc094`), #80 (`339eefa`), #81 (`37b4221`) yang diperiksa secara lokal dari arsip cabang. Status merge tidak diasumsikan. |
| Status draf | Rumus P2/P3, skor ringkas res6/kabupaten, hasil baseline #67 dan serah terima #68 telah dicocokkan dengan kode dan artefak Gold. Menunggu review tim, merge dan validasi ulang GitHub Actions pada hasil integrasi. |

Persetujuan dosen adalah izin melanjutkan pengembangan, bukan bukti bahwa
metode telah teruji unggul atau memperoleh perlindungan HKI.

## 1. Masalah dan hubungan dengan gagasan Progres 1

Calon pelaku UMKM perlu membandingkan jenis usaha dan lokasi berdasarkan
modal yang tersedia, minat pengguna, wilayah, aktivitas usaha di sekitar
lokasi, kompetisi, serta perkiraan kondisi keuangan. Data titik usaha
dan transaksi tidak praktis dihitung ulang untuk setiap interaksi
pengguna, terutama pada aplikasi offline dengan sumber daya terbatas.

Rasio seperti pesaing per sel dan skor peluang tidak bersifat aditif:
menjumlahkan rasio atau skor dari sejumlah sel tidak menghasilkan skor
wilayah yang sah. Selain itu, lingkungan beberapa sel H3 dapat
bertumpang tindih sehingga satu usaha dapat tercatat di lebih dari satu
ring tetangga.

Gagasan P1 dalam [ide_invensi.md](ide_invensi.md) adalah memanfaatkan
statistik cukup yang aditif pada H3 resolusi 8, merangkum komponen
tersebut ke induk resolusi 6 dan wilayah administratif, lalu menghitung
ulang indikator peluang pada tingkat yang dibutuhkan. Ringkasan disimpan
dalam satu DuckDB lokal yang dibaca secara read-only oleh aplikasi.
Sasaran ini mengurangi kebutuhan mengulang pengolahan data titik serta
menjaga konsistensi agregasi. Kinerja kueri res6 dibandingkan dengan penghitungan dari data titik pada bagian 7.

Pada implementasi yang diperiksa, skor res8 dengan ring dan skor ringkas
res6/kabupaten **dihitung sebelum query aplikasi**. Ring dipakai hanya
pada res8. Skor ringkas tidak menggunakan rata-rata skor res8 atau
ring yang bertumpang tindih. Penghitungan dinamis multi-level saat
query, statistik bangunan/jalan, bobot jarak, dan permintaan dari POS
masih merupakan pengembangan lanjutan, bukan fitur yang diklaim sudah
tersedia. Wizard saat ini tetap memakai skor res8.

## 2. Data masukan dan hasil keluaran

| Masukan | Isi dan fungsi | Status saat penyusunan |
|---|---|---|
| `silver_h3_usaha_agregat` | H3 res8, H3 res6, kategori dan jumlah usaha OSM per sel | Dipakai generator P2/P3 untuk fakta pesaing dan aktivitas |
| `silver_h3_res6_usaha_agregat` | Jumlah usaha OSM per induk H3 res6 dan kategori | Dipakai untuk verifikasi konsistensi dengan agregat res8 |
| `silver_wilayah_h3` | ID sel, induk sel, koordinat dan nama wilayah | Dipakai untuk cakupan H3 Kota Bandung |
| `data/referensi/biaya_usaha_demo.csv` | 12 jenis usaha, 11 komponen biaya per jenis, sumber dan asumsi | Dipakai untuk estimasi modal, biaya tetap, harga, biaya variabel |
| `silver_osm_usaha_h3` | Titik usaha OSM per H3 dan kategori | Input pembanding hitung langsung #67 |
| Silver POS sintetis (item dan transaksi) | Frekuensi transaksi per produk dan harga rata-rata | Dipakai #68 untuk produk awal; bukan bukti pembelian riil |
| Silver POS aktual, bangunan, jalan | Potensi masukan pengembangan metode | Belum dipakai untuk menghitung skor atau Q pada generator snapshot contoh |
| Modal, minat, wilayah dari pengguna | Syarat pemilihan kandidat | Dibaca wizard melalui adapter Gold |

Angka kegiatan OSM adalah jumlah usaha **yang terpetakan**, bukan jumlah
penduduk, calon pembeli, tingkat permintaan, atau pendapatan aktual.
Referensi biaya merupakan acuan dan estimasi, bukan pengukuran harga
aktual semua lokasi.

| Keluaran | Grain dan peran |
|---|---|
| `gold_sel_h3` | Satu baris per H3 res8; induk res6, koordinat dan wilayah |
| `gold_rekomendasi` | Satu baris per H3 res8 dan jenis usaha; skor, pesaing sekitar, estimasi modal, Q, BEP, laba dan payback |
| `gold_cube_peluang`, `gold_rollup_wilayah` | Agregat fakta aditif untuk analisis jenis dan wilayah; jangan menjumlahkan pesaing ring |
| `demo_info` | Penanda data simulasi dan catatan ketersediaan sumber |
| `gold_sensitivitas` | Tambahan P3; per jenis usaha/kabupaten/variabel/arah perubahan, bukan input skor |
| `gold_skor_peluang_ringkas` | 132 baris per level/wilayah/jenis: skor res6 dan kabupaten hasil #48 |
| `gold_aturan_produk` | 108 baris aturan asosiasi produk dari pipeline tim |
| `gold_produk_awal` | 43 baris jenis usaha/produk; frekuensi, peringkat dan harga rata-rata dari transaksi sintetis |
| Hasil wizard | Maksimal lima kandidat yang lolos filter pengguna, dengan urutan yang konsisten |

Kontrak kolom dan batasan integrasi mengacu pada
[../kontrak_gold.md](../kontrak_gold.md). Nama aktual keluaran #48 adalah `gold_skor_peluang_ringkas`, bukan
`gold_skor_wilayah` yang diusulkan pada kontrak awal. Konfirmasi
keselarasan kontrak dan pemakaian tabel baru bersama Dev 3.

## 3. Algoritma prototipe res8 dan keuangan

### 3.1. Agregasi dan validasi

Definisikan S sebagai himpunan sel H3 res8 yang tersedia dalam cakupan
Silver. Untuk sel h dan jenis usaha j, P(h,j) adalah jumlah tempat usaha
OSM jenis j pada sel h sendiri. Kategori diselaraskan dengan referensi
biaya, termasuk suffix HP untuk usaha konter.

1. Baca agregat Silver res8, res6 dan wilayah.
2. Validasi setiap H3 res8, induk res6, kategori, jumlah fakta, dan
   keunikan cakupan.
3. Untuk setiap induk p dan jenis j, hitung:

   `P6(p,j) = sum(P(h,j) untuk semua h dengan parent(h,6) = p)`

4. Bandingkan hasil penjumlahan terhadap Silver res6. Jika tidak
   konsisten, generator menolak input. Cube dan rollup dibuat dari
   **fakta per sel sendiri**, bukan dari jumlah pesaing sekitar.
5. Bentuk semua pasangan sel dan jenis usaha dalam referensi. Tidak
   adanya kategori pada sel yang tercakup direpresentasikan sebagai nol
   fakta kategori, bukan pernyataan bahwa tidak ada kebutuhan usaha.

### 3.2. Lingkungan dan skor

Untuk sel i, ambil lingkungan:

```text
N(i) = grid_disk(i, 1) ∩ S
A(i) = sum(total usaha semua jenis pada h, untuk h dalam N(i)) / |N(i)|
C(i,j) = sum(P(h,j), untuk h dalam N(i)) / |N(i)|
M = max_i ln(1 + A(i))

skor(i,j) = 100 × ln(1 + A(i)) / M / (1 + C(i,j)), jika M > 0
skor(i,j) = 0, jika M = 0
```

- N(i) mencakup sel sendiri dan tetangga k=1 dalam cakupan Silver.
  Sel di luar cakupan tidak diasumsikan bernilai nol.
- A(i) merupakan proksi aktivitas komersial; C(i,j) merupakan proksi
  kompetisi dari kategori usaha yang sama.
- Rata-rata mengurangi perbedaan banyaknya sel di batas cakupan. Fungsi
  logaritma membatasi dominasi aktivitas besar, sedangkan pembagi
  (1 + C) memberi penalti kompetisi dan menghindari pembagian nol.
- Skor berada pada rentang 0–100 secara relatif terhadap snapshot.
  Skor bukan probabilitas keberhasilan atau persentase keuntungan.
- Nilai `n_pesaing_sekitar` menyimpan **jumlah** pesaing kategori
  dalam ring, bukan C(i,j). Jangan menjumlahkan antarring.

Implementasi: `pipeline/gold/ke_duckdb_silver.py`, fungsi
`bangun_gold()`, bagian `tetangga`, `aktivitas`, `max_log`,
`kepadatan_pesaing`, dan `skor`. Rumus ini cocok dengan
[prototipe_skor_p2.md](prototipe_skor_p2.md).

### 3.3. Biaya dan hasil keuangan

Biaya modal dan biaya tetap diperoleh dari jumlah komponen CSV:

```text
modal_awal = modal_peralatan + modal_renovasi + modal_stok_awal + modal_izin
biaya_tetap = sewa + gaji + listrik + air + internet (per bulan)
margin = harga_jual - biaya_variabel_per_unit

Q_realistis = round(kapasitas_harian × 26 × (0,4 + 0,6 × skor/100))
```

Jika aktivitas yang tercatat pada ring nol, Q pada simulasi diatur nol.
Kapasitas harian dan 26 hari merupakan **asumsi simulasi**, bukan
observasi transaksi POS. Q tidak dipaksa supaya selalu mencapai BEP.

Fungsi `tiga_skenario()` memanggil `bep()` untuk Q pesimis (0,7Q),
realistis (Q), dan optimis (1,2Q):

```text
BEP unit/bulan = biaya_tetap / margin, jika margin > 0
BEP rupiah = BEP unit × harga
laba bulanan = margin × Q_skenario - biaya_tetap
payback bulan = modal_awal / laba, jika laba > 0 dan margin > 0
```

Untuk margin tidak positif, fungsi lama mengembalikan BEP, laba dan
payback NULL. Untuk laba tidak positif pada margin positif, payback
NULL berarti belum balik modal. Pada modul sensitivitas P3, kerugian
aritmetis saat margin tidak positif tetap dihitung untuk perbandingan;
BEP dan payback tetap NULL. Rujuk [../keuangan_p3.md](../keuangan_p3.md).
Simulasi laba tidak dimasukkan ke omzet atau jumlah transaksi aktual.

### 3.4. Seleksi kandidat dan hasil pengguna

Wizard memilih wilayah (kabupaten/kota), minat (kuliner, jasa, ritel)
dan modal maksimum. Adapter produksi `app/data.py::rekomendasi()`
menjalankan kueri terparameterisasi terhadap DuckDB read-only:

```sql
SELECT *
FROM gold_rekomendasi
WHERE modal_awal <= ?
  AND LOWER(TRIM(kategori_minat)) = ?
  AND kabupaten = ?
ORDER BY skor DESC NULLS LAST,
         CASE WHEN skor IS NULL THEN modal_awal END ASC,
         h3_8 ASC,
         jenis_usaha ASC
LIMIT 5
```

Parameter minat pengguna dinormalisasi dengan strip dan lower.
Kandidat dengan modal persis sama dengan batas tetap diterima.
Filter dilakukan sebelum pemeringkatan dan batas lima hasil. Skor NULL
diletakkan terakhir; jika skor NULL, modal lebih rendah didahulukan.
Jika skor sama, H3 dan jenis usaha menjadi tie-break agar deterministik
berdasarkan grain unik pasangan sel dan jenis. Pada snapshot ini wilayah
yang dipakai adapter adalah kabupaten/kota (belum filter kecamatan
atau pilihan res6). Filter toleransi risiko juga belum tersedia.

### Alur data (implementasi saat ini)

```mermaid
flowchart TD
    A[Silver OSM per sel res8] --> B[Validasi dan penjumlahan ke res6]
    H[Silver wilayah H3] --> B
    B --> C[Fakta per sel]
    C --> D[Ring k=1 dan skor res8]
    C --> E[Cube dan rollup]
    C --> L[Agregasi res6 dan kabupaten]
    L --> M[Skor ringkas tiap level]
    M --> I
    F[Referensi biaya dan asumsi kapasitas] --> G[Q simulasi dan 3 skenario BEP]
    D --> G
    G --> I[(Gold DuckDB)]
    E --> I
    I --> J[Filter modal minat wilayah]
    J --> K[Urutan skor dan top-5]
```

## 4. Contoh hitung satu usaha pada satu lokasi

Contoh ini dihitung ulang dari snapshot Silver P2 yang tersedia dan
dicek kembali terhadap `gold_p3_keuangan.duckdb` (artefak
serah terima terbaru #68). Nilai biaya dan Q tetap estimasi/simulasi. Contoh ini adalah skor res8 (contoh res6 dari keluarga lokasi yang sama
ada pada bagian 6), bukan rekomendasi untuk membuka kedai kopi.

**Kedai kopi, H3 res8 `888c144c85fffff`, Cibiru, Kota Bandung**,
induk H3 res6 `868c144cfffffff`.

| Sel dalam ring k=1 | Semua usaha OSM | Kedai kopi OSM |
|---|---:|---:|
| 888c144c81fffff | 7 | 2 |
| 888c144c85fffff (sel sendiri) | 2 | 1 |
| 888c144c87fffff | 62 | 0 |
| 888c144c8dfffff | 32 | 0 |
| 888c144ca9fffff | 1 | 0 |
| 888c144cabfffff | 19 | 0 |
| 888c144ce3fffff | 30 | 0 |
| **Jumlah** | **153** | **3** |

- Banyak sel dalam ring = 7.
- A = 153 / 7 = 21,857142857.
- C = 3 / 7 = 0,428571429.
- M pada seluruh cakupan snapshot = 4,270695952.
- Skor = 100 × ln(1 + 21,857142857) / 4,270695952 /
  (1 + 0,428571429) = **51,29104462** (sesuai baris Gold).
- Kapasitas kedai kopi = 40 gelas/hari (asumsi).
- Q = round(40 × 26 × (0,4 + 0,6 × 51,29104462/100))
  = **736 gelas/bulan** (simulasi).

| Parameter dari Gold | Nilai |
|---|---:|
| Modal awal estimasi | Rp46.000.000 |
| Biaya tetap estimasi/bulan | Rp10.591.338 |
| Harga jual/gelas | Rp18.000 |
| Biaya variabel/gelas | Rp7.500 |
| Margin/gelas | Rp10.500 |
| BEP unit/bulan | 1.008,70 gelas (ambang unit bulat minimal 1.009 gelas) |

| Skenario | Q gelas/bulan | Laba bulanan (Rp) | Payback |
|---|---:|---:|---|
| Pesimis | 515,2 | -5.181.738 | NULL / belum balik modal |
| Realistis | 736 | -2.863.338 | NULL / belum balik modal |
| Optimis | 883,2 | -1.317.738 | NULL / belum balik modal |

Q skenario dapat berbentuk pecahan karena faktor skenario; nilai tersebut
adalah angka perhitungan model. Dengan contoh filter modal Rp46 juta,
minat kuliner dan wilayah Kota Bandung, kandidat memenuhi filter modal,
minat dan wilayah. Masuk atau tidaknya kandidat pada top-5 bergantung
pada kandidat lain yang lolos, bukan hanya pada skor kandidat ini.

## 5. Kesesuaian dokumen dengan kode dan bukti integritas

| Langkah | File / fungsi |
|---|---|
| Agregat dan konsistensi res8/res6 | `pipeline/gold/ke_duckdb_silver.py::bangun_gold()` |
| Ring dan skor prototipe | `pipeline/gold/ke_duckdb_silver.py::bangun_gold()` |
| Modal dan proyeksi Q | `pipeline/gold/ke_duckdb_silver.py::baca_biaya()`, `KAPASITAS_HARIAN`, `bangun_gold()` |
| BEP dan tiga skenario | `pipeline/gold/keuangan.py::bep()`, `tiga_skenario()` |
| Sensitivitas P3 | `pipeline/gold/sensitivitas_gold.py` |
| Filter dan urutan rekomendasi | `app/data.py::rekomendasi()`; `app/wizard.py::render_wizard()` |
| Skor ringkas res6/kabupaten | `pipeline/gold/skor_ringkas.py::bangun_skor()` |
| Benchmark baseline | `pipeline/gold/banding_baseline.py::banding()` |
| Produk awal dan serah terima | `pipeline/gold/serah_terima.py::siapkan()`, `catatan()` |
| Uji perilaku rekomendasi W4 | `tests/test_rekomendasi_p4.py` (Issue #69) |

Pemeriksaan ulang read-only pada Gold handoff #68:
184 sel res8, 12 jenis usaha, 2.208 pasangan kandidat, total cube
3.127 fakta usaha OSM, serta skor minimum 2,60973976 dan maksimum 100.
Angka 2.208 adalah pasangan kandidat, bukan jumlah pelaku usaha.
Bukti ini mendukung integritas snapshot dan kecocokan contoh rumus,
bukan ketepatan rekomendasi bisnis atau keunggulan terhadap baseline.

Detail pengujian dan perintah reproduksi Issue #69 ada di
[../bukti_w4_r2.md](../bukti_w4_r2.md) dan pembaruan
[../bukti_w4_r2_final.md](../bukti_w4_r2_final.md). Pengujian filter
tidak menggantikan evaluasi metode terhadap pembanding.

## 6. Implementasi skor multi-resolusi (#48)

Kode: `pipeline/gold/skor_ringkas.py::bangun_skor()` (PR #79).
Masukan: agregat usaha res8 dan daftar sel cakupan Silver. Implementasi
membentuk dua level, `res6` dan `kabupaten` (Kota Bandung pada
snapshot ini), menyusun setiap wilayah × 12 jenis, dan mengisi kategori
yang tidak tercatat pada wilayah tercakup dengan jumlah nol.

Untuk grup G pada level L dan jenis usaha j, dengan H(G) sebagai
himpunan sel res8 dalam grup G:

```text
n_sel(G) = |H(G)|
P(G,j) = sum(P(h,j) untuk h anggota H(G))
T(G) = sum(P(G,j) untuk semua 12 jenis j)
A(G) = T(G) / n_sel(G)
C(G,j) = P(G,j) / n_sel(G)
M(L) = max ln(1 + A(G)) untuk G pada level L

skor(G,j) = 100 × ln(1 + A(G)) / M(L) / (1 + C(G,j)), jika M(L) > 0
skor(G,j) = 0, jika M(L) = 0
```

Penjumlahan hanya berlaku pada fakta per sel sendiri. Skor res8 dan
angka ring tidak dijumlahkan; ring lintas sel dapat mencatat usaha yang
sama berulang. Normalisasi dilakukan terpisah pada masing-masing level.
Pada satu kabupaten dengan aktivitas positif, komponen aktivitas
ternormalisasi menjadi 1 sehingga persaingan menentukan urutan jenis.
Cakupan kabupaten belum dinamis lintas kota.

### 6.1. Keluaran dan hasil pemeriksaan

Tabel `gold_skor_peluang_ringkas`: level, wilayah, jenis_usaha, n_sel,
n_usaha_total, n_pesaing, skor. Kunci logis adalah
(level, wilayah, jenis_usaha). n_usaha_total diulang untuk tiap jenis,
jadi jangan dijumlahkan lintas jenis; untuk memeriksa jumlah fakta
usaha per level, jumlahkan n_pesaing (kategori yang saling lepas).

| Level | Wilayah | Jenis | Baris | Total fakta OSM | Rentang skor |
|---|---:|---:|---:|---:|---:|
| res6 | 10 | 12 | 120 | 3.127 | 6,366 – 96,994 |
| kabupaten | 1 | 12 | 12 | 3.127 | 12,242 – 99,459 |

Pembuatan ulang dari snapshot Silver dengan kode #79 menghasilkan
132 baris yang cocok dengan tabel pada database handoff #68:
n_sel, n_usaha_total, n_pesaing, serta skor sama untuk setiap kunci
pada pemeriksaan gabungan lokal. Ini bukti reproduksibilitas snapshot,
bukan validasi omzet atau kelayakan usaha.

### 6.2. Contoh hitungan res6

Jenis **Kedai kopi**, induk lokasi contoh Cibiru pada bagian 4,
H3 res6 `868c144cfffffff`. Angka berasal dari tabel ringkas yang
direproduksi dari Silver, bukan asumsi tambahan.

| Komponen | Nilai |
|---|---:|
| n_sel | 29 |
| n_usaha_total (semua 12 jenis) | 391 |
| n_pesaing (Kedai kopi) | 30 |
| A = 391/29 | 13,482758621 |
| C = 30/29 | 1,034482759 |
| M(res6), maksimum log aktivitas 10 induk | 3,457892725 |
| Skor = 100 × ln(1 + A) / M / (1 + C) | **37,99502619** |

Gold menyimpan skor sekitar 37,9950 pada level res6, peringkat 2 dalam
contoh kedai kopi res6. Nilai ini berbeda dari skor res8 51,2910 karena
cakupan dan normalisasi berbeda. Skor 37,9950 bukan peluang sukses
37,9950 persen.

## 7. Perbandingan dengan baseline (Issue #67, PR #80)

Sumber: [../perbandingan_baseline.md](../perbandingan_baseline.md),
`pipeline/gold/banding_baseline.py` commit `339eefa`.
Pengujian menjalankan top-5 wilayah res6 untuk 12 jenis usaha dalam
setiap ulangan (3 ulangan). Per metode, waktu meliputi 12 kueri dan
pengambilan hasil. Peringkat diurutkan skor menurun, lalu wilayah.
Hasil kedua cara diperiksa pasangan wilayah dan skor (dibulatkan
6 desimal) untuk setiap jenis usaha pada hasil ulangan terakhir.

- **Metode:** membaca skor ringkas yang telah dihitung di DuckDB.
- **Baseline kinerja:** menghitung rumus yang sama langsung dari titik
  OSM dan cakupan wilayah Parquet setiap kali diminta.
- **Pembanding urutan tambahan:** top-5 dari aktivitas A terbesar saja.
  Ini bukan baseline kinerja dan tidak memakai penalti pesaing.

### 7.1. Hasil pengukuran dari pelaksana #67

| Ukuran | Metode | Baseline hitung dari titik |
|---|---:|---:|
| Waktu rata-rata (ms, 12 kueri) | 51,51 | 382,89 |
| Ulangan 1 (ms) | 92,11 | 474,46 |
| Ulangan 2 (ms) | 31,05 | 349,51 |
| Ulangan 3 (ms) | 31,38 | 324,69 |
| Ukuran file data (byte) | 3.101 | 336.981 |
| Top-5 per jenis | Sama | Sama |

Pada pengukuran tersebut, waktu rata-rata baseline dibagi waktu metode
sekitar 7,43 kali; pengurangan waktu sekitar 86,55%. File Parquet
ekspor tabel ringkas (dua level) berukuran sekitar 99,08% lebih kecil
daripada jumlah ukuran Parquet titik dan wilayah untuk baseline.
Ini bukan perbandingan ukuran seluruh DuckDB, memori puncak, atau
seluruh pipeline. Ukuran file bergantung representasi dan kompresi.

### 7.2. Reproduksi review lokal 31 Desember 2026

Sumber input: snapshot Silver P2 yang tersedia dan database #68.
Kode benchmark dijalankan tanpa mengubah input Gold; laporan asli
pelaksana #67 tetap dipertahankan.

| Ukuran | Metode | Baseline hitung dari titik |
|---|---:|---:|
| Waktu rata-rata (ms) | 69,92 | 735,34 |
| Ulangan (ms) | 82,63; 51,99; 75,14 | 1.077,77; 773,83; 354,43 |
| Ukuran file (byte) | 3.104 | 336.981 |
| Top-5 per jenis | Sama | Sama |

Lingkungan review Python 3.12.16, DuckDB 2.0.1. Angka waktu dan ukuran
ekspor sedikit berbeda dan bukan pengukuran terstandar lintas perangkat.
Tes gabungan pada lingkungan review juga berjalan saat benchmark;
jangan gunakan rasio reproduksi ini sebagai klaim kinerja umum.
Hasil kesetaraan top-5 dan contoh tabel peringkat dapat direproduksi.

### 7.3. Perbandingan berdasarkan urutan paling ramai

Contoh kedai kopi dari laporan #67; A dan C dibulatkan.

| Peringkat | Metode: wilayah | Skor | Paling ramai: wilayah | Skor rumus yang sama |
|---|---|---:|---|---:|
| 1 | 868c16b67ffffff | 42,41 | 868c16b6fffffff | 16,11 |
| 2 | 868c144cfffffff | 38,00 | 868c1479fffffff | 16,03 |
| 3 | 868c14787ffffff | 31,85 | 868c144cfffffff | 38,00 |
| 4 | 868c14797ffffff | 29,20 | 868c14797ffffff | 29,20 |
| 5 | 868c146b7ffffff | 27,90 | 868c147b7ffffff | 22,48 |

Irisan 2 dari 5 wilayah. Wilayah dengan A 3,33 dan C 0 mendapat
skor 42,41, sedangkan wilayah dengan A 30,75 dan C 5,21 mendapat
skor 16,11. Ini menunjukkan pengaruh penalti persaingan, bukan
keunggulan akurasi terhadap permintaan atau laba nyata.

### 7.4. Keterbatasan perbandingan

- Satu kota, 184 sel res8, 10 induk res6 dan 12 kategori. Belum
  ada pengujian skala besar atau lintas kota.
- Waktu membangun dan memutakhirkan ringkasan tidak termasuk.
  Urutan pengukuran tetap; cache dingin/panas dan beban perangkat tidak
  dikontrol. Memori puncak, startup aplikasi, dan latensi UI belum diukur.
- Pembanding kinerja memakai rumus yang sama; peringkat yang sama
  menguji kesetaraan hasil, bukan akurasi prediksi bisnis.
- Kasus uji tambahan saat seluruh aktivitas OSM nol menunjukkan
  skor ringkas menjadi 0, sementara baseline belum menjaga penyebut
  normalisasi nol sehingga menghasilkan NaN. Ini tidak muncul pada
  snapshot Bandung; perlu perbaikan dan pengujian regresi #80 sebelum
  menyatakan kesetaraan pada input kosong. Jika sudah diperbaiki,
  catat bukti tes ulang pada PR terkait.
- Target P1 waktu jawab paling lama 3 detik belum diuji sebagai latensi
  aplikasi end-to-end. Tidak ada kesimpulan akurasi terhadap omzet.

## 8. Keterbatasan

- Cakupan OSM tidak merata; jumlah pesaing terpetakan bukan sensus,
  dan aktivitas OSM bukan ukuran permintaan aktual.
- Normalisasi skor relatif terhadap cakupan dataset. Nilai dari
  snapshot atau resolusi berbeda tidak otomatis sebanding.
- Ring dengan bobot seragam tidak memodelkan jarak tempuh, jaringan
  jalan, kepadatan penduduk, atau perilaku pelanggan.
- Input biaya, harga dan kapasitas produksi membutuhkan validasi
  lapangan. Q dan laba contoh merupakan simulasi.
- Snapshot contoh hanya mencakup Kota Bandung; belum membuktikan
  generalisasi ke wilayah lain. Data fixture tes dua wilayah hanya
  untuk pengujian perilaku filter.
- Hasil kinerja di bagian 7 terbatas pada kueri dan snapshot yang diuji.
  Ketepatan terhadap omzet nyata, perbandingan lintas wilayah, dan
  kebaruan teknis belum dibuktikan. Izin dosen bukan bukti kebaruan.
- Produk awal dan aturan asosiasi #68 memakai transaksi sintetis.
  Gold terbaru memiliki sembilan tabel; integrasi UI produk dan skor
  ringkas masih perlu dikonfirmasi oleh Dev 3.

Atribusi sumber spasial: © OpenStreetMap contributors. Sumber biaya
tercantum dalam CSV referensi. Dokumen ini mengembangkan gagasan W1
sambil membatasi klaim pada bukti yang tersedia.
