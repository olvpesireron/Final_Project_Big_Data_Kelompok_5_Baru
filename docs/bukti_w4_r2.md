# R2 P4 — Bukti pengujian Gold dan draf metode

**Ruang lingkup:** Issue #69 (pytest untuk Gold) dan #70 (draf metode).
Tidak mengimplementasikan Issue #67 atau #68.

**Acuan pengujian:** snapshot ZIP branch `develop` pada 30 Desember 2026,
commit `9fc7e8b2e9ee61b31f5727767114493cb0d29902`, dengan tambahan
tes P4 pada dokumen ini. Tes menggunakan fungsi produksi
`app/data.py::rekomendasi()`, yang dibaca wizard. Fixture DuckDB
sementara berisi kandidat sintetis yang mencakup kondisi batas dan tie;
hanya path database dialihkan dalam tes, bukan fungsi kueri/pemeringkatan.
Fixture tidak mewakili hasil observasi UMKM.

## 1. Nama file pengujian dan hasil lokal

Perintah dari root repository (Python 3.12):

```bash
python -m pip install pytest "duckdb>=2.0,<3" "streamlit>=1.40,<2" pandas
python -m pytest tests/test_keuangan.py tests/test_keuangan_p3.py tests/test_rekomendasi_p4.py -v
```

Hasil pengujian lokal aktual terhadap snapshot dan penambahan tes:
```text
collected 46 items
============================== 46 passed in 7.52s ==============================
```

| File | Kategori | Lulus |
|---|---|---:|
| `tests/test_keuangan.py` | Regresi P2: BEP dan skenario | 5 |
| `tests/test_keuangan_p3.py` | Regresi P3: sensitivitas dan materialisasi | 30 |
| `tests/test_rekomendasi_p4.py` | Tambahan W4: filter dan urutan rekomendasi | 11 |
| **Total dalam eksekusi utama** | | **46** |

Lingkungan pengujian lokal: Python 3.12.16, pytest 9.2.0,
DuckDB 2.0.1 dan Streamlit 1.69.0. Durasi merupakan waktu pengujian
lokal, bukan waktu kueri metode rekomendasi.

### Lima tes inti Issue #69 (fitur W4)

| Nama tes (semua di `tests/test_rekomendasi_p4.py`) | Perilaku yang diperiksa | Hasil lokal |
|---|---|---|
| `test_w4_modal_di_bawah_kebutuhan_tersaring` | Modal Rp11.999.999 menolak kandidat Rp12 juta dan lebih mahal, tetapi kandidat yang mampu tetap muncul | PASSED |
| `test_w4_modal_tepat_sama_diterima` | Batas Rp12 juta menerima ketiga kandidat dengan modal tepat Rp12 juta | PASSED |
| `test_w4_filter_minat_dan_normalisasi` | Minat jasa hanya menghasilkan jenis jasa, termasuk normalisasi spasi dan kapital | PASSED |
| `test_w4_filter_wilayah` | Hanya kandidat dari kabupaten yang dipilih tampil, walau kandidat wilayah lain memiliki skor tinggi | PASSED |
| `test_w4_skor_sama_urutan_konsisten` | Urutan skor seri mengikuti H3 dan jenis usaha, termasuk batas top-5; hasil tetap sama setelah urutan insert dibalik dan cache dibersihkan | PASSED |

### Enam tes tambahan W4

| Nama tes | Yang diuji | Hasil lokal |
|---|---|---|
| `test_w4_top_lima_setelah_semua_filter` | Batas 5 diterapkan setelah semua filter dan pemeringkatan | PASSED |
| `test_w4_skor_null_di_belakang_dan_modal_fallback` | Skor NULL di belakang, modal lebih kecil dan H3 menjadi urutan fallback | PASSED |
| `test_w4_hasil_kosong_jika_tidak_ada_kandidat[modal]` | Tidak ada kandidat jika modal terlalu kecil | PASSED |
| `test_w4_hasil_kosong_jika_tidak_ada_kandidat[minat]` | Tidak ada kandidat untuk minat yang tidak tersedia | PASSED |
| `test_w4_hasil_kosong_jika_tidak_ada_kandidat[wilayah]` | Tidak ada kandidat untuk wilayah yang tidak tersedia | PASSED |
| `test_w4_adapter_gold_read_only` | Adapter membuka Gold dengan akses read-only | PASSED |

Tes ini memvalidasi perilaku yang disyaratkan W4 terhadap adapter saat
ini. Tes wajib dijalankan ulang setelah perubahan fungsi rekomendasi
dan pemeringkatan dari pekerjaan paralel W4 terintegrasi. Jika antarmuka
produksi atau skema Gold berubah, sesuaikan fixture dan panggilan fungsi
dengan kontrak akhir, bukan mengimplementasikan ulang logika produksi
di dalam tes.

## 2. Uji tambahan terhadap artefak Gold P3 (lokal)

Tes integrasi lama `tests/test_integrasi_gold_p3.py::test_gold_p3_handoff`
juga dijalankan dengan salinan artefak Gold P3 yang telah divalidasi
sebelumnya di `dist/gold_p3_keuangan.duckdb`:

```bash
python -m pytest tests/test_integrasi_gold_p3.py -v
```

Hasil aktual:
```text
tests/test_integrasi_gold_p3.py::test_gold_p3_handoff PASSED
============================== 1 passed in 2.31s ===============================
```

Tes memeriksa koneksi read-only, 2.208 kandidat, 184 sel, 96 baris
sensitivitas serta delapan skenario sensitivitas per jenis/wilayah.
Artefak tidak dimasukkan ke commit baru. Ini eksekusi terpisah,
bukan tambahan dalam hitungan 46. Tes Spark FP-Growth dan cube tidak
termasuk eksekusi utama yang khusus regresi keuangan dan rekomendasi.

## 3. GitHub Actions

Workflow: `.github/workflows/dev2-gold-p4.yml` (Dev 2 - P4 Pengujian Gold).
Workflow berjalan saat push ke `feature/r2-validasi-p4`, PR ke develop,
atau manual jika sudah tersedia. Job menguji regresi keuangan dan tes
rekomendasi P4; mengunggah JUnit XML sebagai artifact `pytest-gold-p4`.
Tidak perlu download Silver, data POS, atau menggunakan secret. Tes W4
tidak boleh di-skip hanya karena implementasi yang diuji gagal.

**Status GitHub Actions: SUCCESS.**

- Workflow: Dev 2 - P4 Pengujian Gold
- Run: #1
- Commit: bc14ec5
- Tanggal: 30 Desember 2026
- Durasi workflow: 31 detik
- Pengujian regresi P2 dan P3: berhasil
- Pengujian W4: 11 passed in 1.36s

Seluruh lima persyaratan pengujian Issue #69 terpenuhi.
Pengujian akan dijalankan ulang setelah perubahan W4 lainnya terintegrasi.
## 4. Draf metode (Issue #70)

File: [hki/metode.md](hki/metode.md). Memuat masalah dan ide P1, sumber
data, rumus prototipe, alur kode, contoh Kedai kopi Cibiru yang dihitung
ulang dari artefak/snapshot sebelumnya, keterbatasan serta rancangan
dan format evaluasi W4.

Bagian metode v1 dan perbandingan baseline dari Issue 5 masih menunggu
hasil aktual tim. Draf dapat direview sekarang; lengkapi angka,
rumus final, commit, dan bukti evaluasi setelah tersedia sebelum
menutup issue #70. Tidak ada perubahan terhadap kode produksi, fungsi
keuangan, database atau kontrak Gold dalam penambahan file ini.
