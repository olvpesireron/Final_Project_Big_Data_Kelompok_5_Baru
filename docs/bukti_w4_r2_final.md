# Bukti validasi gabungan R2 P4 — tambahan Issue #69 dan #70

Tanggal: 31 Desember 2026. Dokumen ini melengkapi `bukti_w4_r2.md`;
tidak mengganti bukti GitHub Actions awal yang telah dicatat.

## Acuan pengujian

- Snapshot develop: `9fc7e8b2e9ee61b31f5727767114493cb0d29902`.
- Perubahan tes W4 #78 dan file tambahan PR #79 (`f1fc094`),
  #80 (`339eefa`), #81 (`37b4221`) digabung lokal dari arsip.
  Ini simulasi integrasi untuk review, bukan bukti merge aktual.
- Database handoff terbaru #68: `dist/gold_p3_keuangan.duckdb`,
  salinan lokal dari file yang diterima tim, di luar commit.
- Python 3.12.16; DuckDB 2.0.1; H3 4.5.1; Streamlit 1.69.0.

## Hasil tes lokal

| File | Lulus |
|---|---:|
| tests/test_keuangan.py dan tests/test_keuangan_p3.py | 35 |
| tests/test_rekomendasi_p4.py — Issue #69 | 11 |
| tests/test_skor_ringkas.py — Issue #48 | 5 |
| tests/test_banding_baseline.py — Issue #67 | 3 |
| tests/test_serah_terima.py — Issue #68 | 3 |
| tests/test_integrasi_gold_p3.py — handoff #68 | 1 |
| **Total** | **58** |

Ringkasan pytest: `58 passed in 16.90s`. Tidak ada skip pada
eksekusi tersebut. Suite yang dipilih adalah regresi keuangan,
rekomendasi, skor ringkas, baseline, handoff, dan integrasi Gold.
Bukan seluruh tes repo (misalnya Spark dan autentikasi).

```bash
python -m pytest tests/test_keuangan.py tests/test_keuangan_p3.py tests/test_rekomendasi_p4.py tests/test_skor_ringkas.py tests/test_banding_baseline.py tests/test_serah_terima.py tests/test_integrasi_gold_p3.py -v
```

Tes integrasi terakhir memerlukan file handoff pada folder dist.
Jika belum tersedia, tes tersebut dapat di-skip oleh kode lama;
jangan melaporkannya sebagai lulus. GitHub Actions yang hanya memakai
fixture tidak memerlukan database handoff. Jalankan 57 tes tanpa tes
integrasi artefak untuk CI, lalu cek jumlah lulus pada log aktual.

Lima syarat utama #69 tetap tercakup: modal kurang tersaring,
modal tepat sama diterima, minat dan wilayah sesuai, serta
urutan tie deterministik. Tes tambahan mencakup batas top-5,
skor NULL, hasil kosong, dan adapter read-only.

## Validasi artefak dan metode

Gold #68 memiliki sembilan tabel, termasuk 2.208 kandidat,
184 sel H3, 96 baris sensitivitas, 132 skor ringkas, 108 aturan produk,
dan 43 produk awal. Skor ringkas yang dibuat ulang cocok pada semua
132 kunci dengan artefak handoff. Total usaha 3.127 per level.
Benchmark #67 menghasilkan top-5 yang sama untuk 12 jenis.
Nilai benchmark pelaksana #67 dan reproduksi terpisah telah dicatat
pada `hki/metode.md`, bersama keterbatasan dan contoh hitung.

Smoke test sebelumnya dengan aplikasi snapshot develop tersebut
dan database baru: wizard serta kalkulator dapat dieksekusi dalam
Streamlit AppTest tanpa exception; mode basis data read-only dan
keluaran filter/sensitivitas tersedia. Uji ini bukan uji semua halaman,
dan belum membuktikan UI produk awal atau skor ringkas terintegrasi.

Catatan kasus batas tambahan #80: pada fixture dengan satu wilayah
tercakup dan nol titik usaha, skor ringkas 0 sedangkan baseline NaN,
menghasilkan ValueError kesetaraan. Snapshot aktual tidak mengalami
masalah. Koordinasikan perbaikan CASE WHEN maksimum log > 0 pada
baseline dan tes khusus dengan pemilik PR; catat hasil ulang jika
perbaikan masuk. Tidak ada kode produksi milik tim yang diubah dalam
review ini.

## GitHub Actions dan serah terima

- Bukti awal #69: run #1 commit bc14ec5, berhasil; 11 tes rekomendasi
  W4 lulus dalam 1,36 detik dan langkah regresi P2/P3 berhasil.
  Lihat `bukti_w4_r2.md` untuk bukti awal.
- **Validasi CI gabungan:** menunggu PR terkait masuk ke develop,
  sinkronisasi cabang finalisasi, serta eksekusi workflow terbaru.
  Setelah selesai, catat tautan run, commit dan jumlah tes lulus aktual
  di sini; jangan menyamakan hasil lokal dengan hasil CI.
- #70: draf metode telah dilengkapi hasil baseline, contoh res6,
  rujukan kode, dan keterbatasan; menunggu review tim.
- Biaya, Q, laba dan produk adalah simulasi/estimasi; skor OSM adalah
  proksi dan bukan bukti kelayakan bisnis.
