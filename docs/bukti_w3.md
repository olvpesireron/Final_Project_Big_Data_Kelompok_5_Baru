# Bukti Pengerjaan Minggu 3 (W3)
## Developer 1 – Data Platform Engineer

**Proyek:** TitikRintis
**Mata Kuliah:** Pengantar Big Data (SDT-3331)
**Wilayah Studi:** Kota Bandung, Jawa Barat
**Tanggal Pengujian:** 23 Desember 2026

---

## 1. Tujuan Pengerjaan W3

Pada minggu ketiga, pekerjaan difokuskan pada pembangunan pipeline
pemrosesan transaksi POS secara streaming menggunakan Apache Spark
Structured Streaming.

Pipeline dirancang untuk menerima data transaksi dalam format JSON,
menghubungkannya dengan data UMKM, menerapkan event-time watermark,
melakukan agregasi omzet per jam berdasarkan lokasi H3 dan jenis usaha,
serta menyimpan hasil pemrosesan ke lapisan Silver.

## 2. Simulasi Transaksi POS

### Script
`pipeline/simulator_transaksi_kasir.py`

Simulator membaca data transaksi POS dari:

`data/bronze/transaksi_pos`

Transaksi yang memenuhi kriteria valid dipilih untuk disimulasikan
dan dikirimkan secara bertahap dalam format JSON ke:

`data/landing/pos/`

Hasil simulator terdiri atas 10 file JSON transaksi dengan
masing-masing 500 transaksi.

Untuk pengujian pipeline final V3, 10 file transaksi tersebut
disiapkan pada folder:

`data/landing/pos_final_v3`

Pemeriksaan SHA-256 terhadap seluruh pasangan file membuktikan
bahwa 10 file transaksi pada kedua folder identik.

### Hasil simulasi

| Indikator | Hasil |
|---|---:|
| Transaksi valid tersedia | 9.907 |
| Transaksi yang disimulasikan | 5.000 |
| Jumlah file JSON transaksi | 10 |
| Transaksi per file | 500 |
| Transaksi terlambat | 100 |
| Persentase transaksi terlambat | 2% |
| Keterlambatan minimum | 30 menit |
| Keterlambatan maksimum | 120 menit |
| Transaksi di luar rentang keterlambatan | 0 |

Simulasi menghasilkan 5.000 transaksi. Sebanyak 100 transaksi
(2%) diberi karakteristik keterlambatan event-time antara 30 sampai
120 menit.

Informasi keterlambatan disimpan dalam atribut audit:
- `simulasi_terlambat`
- `keterlambatan_menit`

## 3. Persiapan Data Streaming

Data transaksi dibaca dari folder:

`data/landing/pos_final_v3`

Folder tersebut berisi 13 file JSON, terdiri atas:
- 10 file transaksi hasil simulator yang identik dengan file
  pada `data/landing/pos`.
- 3 file kontrol watermark (`zz_watermark_01.json` sampai
  `zz_watermark_03.json`).

File kontrol watermark memiliki atribut `is_watermark_control=true`,
`id_trx=-1`, dan `total=0`. Waktu event-time ketiga file tersebut
adalah 00:38, 00:39, dan 00:40 pada 31 Desember 2026.

File kontrol digunakan untuk membantu memajukan event-time
watermark dalam pengujian. Data kontrol tidak dihitung sebagai
transaksi bisnis dan tidak dimasukkan ke hasil agregasi transaksi.

Data UMKM yang digunakan sebagai referensi join berasal dari:

`data/bronze/umkm_mitra`

Jumlah data UMKM yang berhasil dibaca adalah 500 baris.

Data transaksi dihubungkan dengan data UMKM menggunakan kolom
identitas UMKM (`id_umkm`). Informasi lokasi H3 dan jenis usaha
diperoleh dari data referensi UMKM.

## 4. Implementasi Structured Streaming

### Script
`pipeline/streaming_transaksi_pos_final_v3.py`

### Konfigurasi pipeline

| Komponen | Konfigurasi |
|---|---|
| Input transaksi | `data/landing/pos_final_v3` |
| Output Silver | `data/silver/streaming_omzet_jam_final_v3` |
| Checkpoint | `data/checkpoints/streaming_transaksi_pos_final_v3` |
| Log | `data/logs/streaming_transaksi_pos_final_v3` |
| Format input | JSON |
| Jumlah file per trigger | 1 |
| Trigger interval | 2 detik |
| Event-time watermark | 2 jam |
| Ukuran window agregasi | 1 jam |
| Metode penyimpanan | `foreachBatch` |
| Format output | Parquet |

Pipeline menggunakan `readStream` untuk membaca file JSON secara
bertahap. Pembacaan dibatasi menggunakan `maxFilesPerTrigger=1`.

Watermark diterapkan pada event time dengan toleransi keterlambatan
selama 2 jam. Agregasi dilakukan menggunakan window waktu 1 jam
berdasarkan:
- Window waktu transaksi.
- H3 resolusi 8 (`h3_8`).
- Jenis usaha (`jenis_usaha`).

## 5. Implementasi foreachBatch

Hasil agregasi disimpan menggunakan mekanisme `foreachBatch`.

Setiap microbatch diperiksa dan hasil agregasi yang memiliki
`jumlah_transaksi > 0` ditulis ke direktori output Silver berdasarkan
identitas batch.

Hasil pemrosesan juga dicatat dalam log agar jumlah data pada setiap
microbatch dapat diperiksa.

### Hasil microbatch

| Batch ID | Jumlah baris agregasi |
|---:|---:|
| 0 | 0 |
| 1 | 460 |
| 2 | 505 |
| 3 | 480 |
| 4 | 501 |
| 5 | 480 |
| 6 | 503 |
| 7 | 464 |
| 8 | 488 |
| 9 | 519 |
| 10 | 477 |
| 11 | 23 |
| 12 | 0 |
| 13 | 0 |

Total hasil agregasi yang tersimpan adalah 4.900 baris.

Batch kosong tidak menghasilkan direktori output agregasi.

## 6. Skema Output Silver

Output disimpan dalam format Parquet pada:

`data/silver/streaming_omzet_jam_final_v3`

Struktur skema output:

| Kolom | Tipe Data | Keterangan |
|---|---|---|
| `window` | struct | Informasi window waktu |
| `window.start` | timestamp | Awal window |
| `window.end` | timestamp | Akhir window |
| `h3_8` | string | Identitas sel H3 resolusi 8 |
| `jenis_usaha` | string | Kategori atau jenis usaha |
| `jumlah_transaksi` | long | Jumlah transaksi dalam agregasi |
| `omzet` | long | Total omzet dalam agregasi |
| `batch_id` | integer | Identitas microbatch |

## 7. Hasil Validasi Output Streaming

Audit dilakukan dengan membaca kembali seluruh file Parquet
hasil streaming.

### Hasil audit

| Indikator | Hasil |
|---|---:|
| Total baris agregasi | 4.900 |
| Total transaksi | 5.000 |
| Total omzet | Rp211.493.000 |
| Kelompok agregasi unik | 4.900 |
| Jumlah kunci agregasi duplikat | 0 |

Kunci agregasi diperiksa berdasarkan kombinasi:
- `window.start`
- `window.end`
- `h3_8`
- `jenis_usaha`

Hasil pemeriksaan menunjukkan bahwa seluruh 4.900 kelompok
agregasi bersifat unik dan tidak ditemukan kunci agregasi duplikat.

## 8. Pengujian Restart dan Checkpoint

Pengujian dilakukan dengan menjalankan kembali script
`pipeline/streaming_transaksi_pos_final_v3.py` menggunakan
direktori input, output, dan checkpoint yang sama.

Direktori checkpoint:

`data/checkpoints/streaming_transaksi_pos_final_v3`

Checkpoint memiliki catatan offset dan commit sampai batch ID 13.

### Perbandingan sebelum dan sesudah restart

| Indikator | Sebelum Restart | Sesudah Restart |
|---|---:|---:|
| Total baris agregasi | 4.900 | 4.900 |
| Total transaksi | 5.000 | 5.000 |
| Total omzet | Rp211.493.000 | Rp211.493.000 |
| Kelompok agregasi unik | 4.900 | 4.900 |
| Kunci agregasi duplikat | 0 | 0 |
| Offset terakhir | 13 | 13 |
| Commit terakhir | 13 | 13 |

### Kesimpulan pengujian

Setelah aplikasi dijalankan ulang dengan checkpoint yang sama,
progress pemrosesan tetap tercatat sampai batch 13.

Hasil audit setelah restart menunjukkan jumlah agregasi, jumlah
transaksi, total omzet, dan jumlah kelompok unik tetap sama.
Tidak ditemukan kunci agregasi duplikat.

Dengan demikian, pengujian restart menunjukkan bahwa checkpoint
dapat digunakan untuk mempertahankan progress pemrosesan dan hasil
output tetap konsisten setelah aplikasi dijalankan kembali.

## 9. Lokasi Artefak W3

| Artefak | Lokasi |
|---|---|
| Simulator POS | `pipeline/simulator_transaksi_kasir.py` |
| Pipeline streaming | `pipeline/streaming_transaksi_pos_final_v3.py` |
| Landing transaksi | `data/landing/pos_final_v3` |
| Output Silver | `data/silver/streaming_omzet_jam_final_v3` |
| Checkpoint | `data/checkpoints/streaming_transaksi_pos_final_v3` |
| Log streaming | `data/logs/streaming_transaksi_pos_final_v3` |

## 10. Kesimpulan W3

Pengerjaan W3 telah menghasilkan pipeline transaksi POS berbasis
Apache Spark Structured Streaming.

Pipeline berhasil:
1. Menyimulasikan 5.000 transaksi POS dalam format JSON.
2. Menghasilkan 2% transaksi dengan keterlambatan event-time.
3. Membaca transaksi menggunakan Structured Streaming.
4. Menggabungkan transaksi dengan data referensi UMKM.
5. Menerapkan watermark 2 jam dan window agregasi 1 jam.
6. Menghitung jumlah transaksi dan omzet berdasarkan H3 serta
   jenis usaha.
7. Menyimpan hasil agregasi ke Silver menggunakan `foreachBatch`.
8. Mempertahankan progress pemrosesan melalui checkpoint.
9. Memvalidasi konsistensi output setelah pengujian restart.

**Hasil akhir:** 5.000 transaksi berhasil direpresentasikan dalam
4.900 kelompok agregasi dengan total omzet Rp211.493.000 dan
tanpa kunci agregasi duplikat.

---

## Catatan Versi Dataset (25 Desember 2026)

Dataset Bronze transaksi POS dan detail item transaksi
diperbarui pada 25 Desember 2026 untuk kebutuhan
pengujian Market Basket Analysis oleh Developer 2.

Bukti dan hasil pemrosesan W3 yang tercantum dalam dokumen
ini merupakan hasil dari snapshot dataset yang digunakan
ketika W3 dijalankan.

Pembaruan dataset Bronze tidak mengubah hasil streaming
W3 yang sudah tersimpan, meliputi:
- Landing transaksi POS W3.
- Silver agregasi omzet.
- Checkpoint streaming.
- Log pemrosesan.

Jika simulator W3 dijalankan kembali, simulator akan membaca
dataset Bronze terbaru dan dapat menghasilkan snapshot
yang berbeda dari hasil W3 sebelumnya.
