# Perbandingan metode dengan baseline, Issue #67

- Metode: membaca tabel skor yang sudah dihitung (res6).
- Baseline: menghitung rumus yang sama dari data titik saat ditanya.
- Tugas: 5 wilayah teratas untuk 12 jenis usaha, diulang 3 kali.
- Hasil kedua cara sudah diperiksa sama.

| Ukuran | Metode | Baseline |
|---|---|---|
| Waktu rata-rata (ms) | 51.51 | 382.89 |
| Tiap ulangan (ms) | 92.11; 31.05; 31.38 | 474.46; 349.51; 324.69 |
| Ukuran data (byte) | 3101 | 336981 |

## Contoh: Kedai kopi
Urutan metode dibanding urutan sederhana (paling ramai saja).

| Peringkat | Cara | Wilayah res6 | Skor | Usaha per sel | Pesaing per sel |
|---|---|---|---|---|---|
| 1 | Metode | 868c16b67ffffff | 42.41 | 3.33 | 0.00 |
| 2 | Metode | 868c144cfffffff | 38.00 | 13.48 | 1.03 |
| 3 | Metode | 868c14787ffffff | 31.85 | 8.92 | 1.08 |
| 4 | Metode | 868c14797ffffff | 29.20 | 12.02 | 1.54 |
| 5 | Metode | 868c146b7ffffff | 27.90 | 8.31 | 1.31 |
| 1 | Ramai | 868c16b6fffffff | 16.11 | 30.75 | 5.21 |
| 2 | Ramai | 868c1479fffffff | 16.03 | 27.62 | 5.05 |
| 3 | Ramai | 868c144cfffffff | 38.00 | 13.48 | 1.03 |
| 4 | Ramai | 868c14797ffffff | 29.20 | 12.02 | 1.54 |
| 5 | Ramai | 868c147b7ffffff | 22.48 | 11.86 | 2.29 |

## Keterbatasan
- Data kecil (satu kota) dan diukur di satu laptop.
- Waktu metode belum termasuk membuat tabel, yang dilakukan sekali.
- Metode memang mengurangi skor bila pesaing banyak, jadi urutan yang berbeda dari baseline bukan bukti lebih tepat.
- Ketepatan terhadap omzet nyata belum diuji.
