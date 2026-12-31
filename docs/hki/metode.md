# TitikRintis — Draf metode orisinal rekomendasi peluang usaha

> **Draf internal tim (Progres 4, Issue #70).** Simpan pada repository privat.
> Dokumen ini untuk review sebelum presentasi, bukan naskah klaim HKI final.

| Atribut | Keterangan |
|---|---|
| Metode yang dipilih | R2.3(a): skor peluang usaha multi-resolusi berbasis H3; analisis sel tetangga sebagai pengembangan tambahan |
| Persetujuan | Pak Bakti Siregar, 23 Desember 2026, melalui WhatsApp: metode boleh dilanjutkan |
| Acuan kode saat penyusunan | Snapshot branch `develop`, commit `9fc7e8b2e9ee61b31f5727767114493cb0d29902` |
| Status draf | Rumus prototipe dan contoh aktual snapshot P2/P3 telah dicocokkan dengan kode. Hasil metode W4 dan perbandingan baseline masih menunggu pekerjaan paralel tim. |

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
menjaga konsistensi agregasi. Keunggulan kinerja masih harus diukur.

Pada kode yang tersedia saat ini, **prototipe P2/P3 menghitung skor pada
H3 res8 sebelum query aplikasi**. Validasi agregat res8/res6 sudah
tersedia, tetapi skor multi-resolusi saat query, statistik bangunan/jalan,
bobot jarak, dan permintaan dari POS belum diterapkan dalam generator
tersebut. Bagian 6 membedakan rancangan lanjutan dari implementasi yang
sudah dapat diuji.

## 2. Data masukan dan hasil keluaran

| Masukan | Isi dan fungsi | Status saat penyusunan |
|---|---|---|
| `silver_h3_usaha_agregat` | H3 res8, H3 res6, kategori dan jumlah usaha OSM per sel | Dipakai generator P2/P3 untuk fakta pesaing dan aktivitas |
| `silver_h3_res6_usaha_agregat` | Jumlah usaha OSM per induk H3 res6 dan kategori | Dipakai untuk verifikasi konsistensi dengan agregat res8 |
| `silver_wilayah_h3` | ID sel, induk sel, koordinat dan nama wilayah | Dipakai untuk cakupan H3 Kota Bandung |
| `data/referensi/biaya_usaha_demo.csv` | 12 jenis usaha, 11 komponen biaya per jenis, sumber dan asumsi | Dipakai untuk estimasi modal, biaya tetap, harga, biaya variabel |
| Silver POS, bangunan, jalan | Potensi masukan pengembangan metode | Belum dipakai untuk menghitung skor atau Q pada generator snapshot contoh; jangan menggantinya dengan angka observasi fiktif |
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
| Hasil wizard | Maksimal lima kandidat yang lolos filter pengguna, dengan urutan yang konsisten |

Kontrak kolom dan batasan integrasi mengacu pada
[../kontrak_gold.md](../kontrak_gold.md). Tabel `gold_skor_wilayah`
merupakan usulan pengembangan multi-resolusi di kontrak; belum terdapat
pada artefak Gold P3 yang digunakan untuk contoh di dokumen ini.

## 3. Algoritma prototipe yang sudah terdapat di branch develop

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
    F[Referensi biaya dan asumsi kapasitas] --> G[Q simulasi dan 3 skenario BEP]
    D --> G
    G --> I[(Gold DuckDB)]
    E --> I
    I --> J[Filter modal minat wilayah]
    J --> K[Urutan skor dan top-5]
```

## 4. Contoh hitung satu usaha pada satu lokasi

Contoh ini dihitung ulang dari snapshot Silver P2 yang tersedia dan
dicek terhadap `gold_p3_keuangan_verified.duckdb` (artefak lokal
handoff P3). Nilai biaya dan Q tetap estimasi/simulasi. Contoh ini bukan
hasil metode v1 W4 dan bukan rekomendasi untuk membuka kedai kopi.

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
| Uji perilaku rekomendasi W4 | `tests/test_rekomendasi_p4.py` (Issue #69) |

Pemeriksaan ulang read-only pada snapshot Gold P3 lokal:
184 sel res8, 12 jenis usaha, 2.208 pasangan kandidat, total cube
3.127 fakta usaha OSM, serta skor minimum 2,60973976 dan maksimum 100.
Angka 2.208 adalah pasangan kandidat, bukan jumlah pelaku usaha.
Bukti ini mendukung integritas snapshot dan kecocokan contoh rumus,
bukan ketepatan rekomendasi bisnis atau keunggulan terhadap baseline.

Detail pengujian dan perintah reproduksi Issue #69 ada di
[../bukti_w4_r2.md](../bukti_w4_r2.md). Pengujian filter tidak
menggantikan evaluasi metode v1 terhadap pembanding.

## 6. Rancangan pengembangan multi-resolusi W4 (menunggu implementasi tim)

Sesuai ide P1, pada tingkat H3 res6 atau wilayah administratif,
komponen aditif per sel harus diringkas dulu: jumlah usaha per jenis,
total bangunan, luas bangunan, panjang jalan, dan agregat transaksi/omzet
yang benar-benar tersedia. Statistik yang tidak tersedia tetap tidak
diketahui, bukan nol secara otomatis.

Untuk suatu grup G dan jenis j, sebagai aturan konsistensi:

```text
P(G,j) = sum(P(h,j) untuk setiap h anggota G)
```

Setelah komponen aditif disatukan, indikator/rasio dan skor v1 dihitung
ulang dengan rumus yang diimplementasikan dan disetujui dalam review
teknis. Tidak boleh membentuk skor induk dengan menjumlahkan skor anak
atau pesaing ring yang bertumpang tindih. Penggunaan bobot ring atau
akses jalan harus dijelaskan bila memang diterapkan; belum boleh
diklaim sebagai bagian kode saat ini.

**Tindakan setelah pekerjaan paralel W4 diterima:** catat nama file,
fungsi dan commit metode v1; tulis rumus, normalisasi, bobot, definisi
komponen tersedia/tidak tersedia, grain dan skema hasil aktual; ganti
contoh atau tambahkan satu contoh hitung v1 yang direproduksi dari
artefak tersebut. Konfirmasi perubahan kontrak Gold bersama tim dan
ulang pengujian #69 terhadap adapter yang akhirnya dipakai wizard.

## 7. Perbandingan dengan baseline (dependensi Issue 5 dalam daftar W4)

**Status: belum tersedia pada snapshot branch develop yang diperiksa.**
Issue #70 mengharuskan hasil perbandingan dari Issue 5; masukkan hasil
aktual pekerjaan tersebut setelah tim menyerahkan kode dan bukti
pengukuran. Tabel di bawah adalah rencana pencatatan, bukan hasil.
Tidak ada nilai peningkatan yang diisi dengan asumsi.

| Aspek evaluasi | Baseline | Metode v1 | Keterangan yang harus disertakan |
|---|---|---|---|
| Definisi pembanding dan rumus | Menunggu hasil | Menunggu hasil | Gunakan pembanding sesuai issue; jelaskan komponennya, cakupan, dan sumber |
| Kinerja kueri (detik) | Belum diukur | Belum diukur | Kueri, dataset, perangkat dan kondisi cache identik; laporkan tiga pengulangan, rata-rata/median |
| Ukuran data yang dipakai (byte/MB) | Belum diukur | Belum diukur | Gunakan input dengan ruang lingkup fungsi setara |
| Memori puncak (MB), jika diukur | Belum diukur | Belum diukur | Lingkungan dan cara ukur sama |
| Tumpang tindih top-5 dan/atau kualitas | Belum diukur | Belum diukur | Jelaskan apakah konsistensi peringkat atau kualitas prediksi; ukuran kualitas perlu data pembanding yang bermakna |

Minimal catat commit, tanggal, snapshot, perangkat, parameter/kueri
pengujian, jumlah pengulangan, hasil mentah dan ringkasan. Target P1
waktu jawab ≤ 3 detik adalah hipotesis yang perlu diuji, bukan angka
hasil. Bila keunggulan tidak terlihat, laporkan sesuai data dan jelaskan
mengapa. Perbedaan top-5 saja tidak membuktikan kualitas yang lebih baik.

Setelah hasil tersedia, masukkan angka/aspek yang benar-benar dinilai
dalam Issue 5 dan tautan PR/log-nya. Pertahankan keterangan keterbatasan
hasil. Jangan menutup Issue #70 sebagai lengkap sebelum bagian ini
terisi dan reviewer mencocokkannya dengan kode v1.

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
- Tanpa hasil perbandingan dan data uji yang relevan, belum dapat
  menyimpulkan bahwa metode lebih cepat, lebih akurat, atau lebih
  baik dari baseline. Izin dosen bukan bukti kebaruan teknis.

Atribusi sumber spasial: © OpenStreetMap contributors. Sumber biaya
tercantum dalam CSV referensi. Dokumen ini mengembangkan gagasan W1
sambil membatasi klaim pada bukti yang tersedia.
