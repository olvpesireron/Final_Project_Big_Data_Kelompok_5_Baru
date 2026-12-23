# R2 P3 — Model keuangan dan analisis sensitivitas

Issue #45 dan #46. Dikembangkan sebagai tambahan Gold tanpa mengubah
API `pipeline/gold/keuangan.py` yang sudah dipakai Developer 3,
pipeline POS, maupun implementasi skor peluang teman satu tim.

## Issue #45 — BEP, laba, dan balik modal tiga skenario

Fungsi `tiga_skenario()` menggunakan faktor Q pesimis 0,7, realistis
1,0, dan optimis 1,2. Biaya tetap, modal, harga jual, dan biaya variabel
sama pada ketiga skenario. BEP unit tidak berubah selama biaya dan
harga tetap. Laba bulanan = (harga − biaya variabel) × Q − biaya tetap.
Lama balik modal = modal awal / laba jika laba > 0. Jika laba ≤ 0
atau margin tidak positif, nilai balik modal tetap NULL. Pada aplikasi,
NULL dengan laba ≤ 0 ditampilkan sebagai "belum balik modal";
margin tidak positif berarti BEP tidak tersedia.

Kalkulator R3 tetap dapat menggunakan `bep()` dan `tiga_skenario()`.
Uji tambahan ada di `tests/test_keuangan_p3.py`.

Contoh manual dari soal (kedai kopi: biaya tetap Rp9 juta, harga
Rp18.000, biaya variabel Rp7.000, modal Rp60 juta, Q 1.500 unit/bulan):

| Skenario | Q per bulan | BEP unit/bulan | Laba/bulan (Rp) | Balik modal (bulan) |
|---|---:|---:|---:|---:|
| Pesimis | 1.050 | 818,18 | 2.550.000 | 23,53 |
| Realistis | 1.500 | 818,18 | 7.500.000 | 8,00 |
| Optimis | 1.800 | 818,18 | 10.800.000 | 5,56 |

Angka hanya contoh hitungan, bukan rekomendasi investasi atau hasil observasi.

## Issue #46 — Sensitivitas ±10%

Perubahan dilakukan **satu variabel per baris**, sementara faktor lain
tetap. Empat variabel mencakup permintaan issue #46 dan kontrak Gold:

- `harga`: harga jual per unit ±10%.
- `penjualan`: Q per bulan ±10%.
- `sewa`: hanya komponen biaya tetap sewa ±10%, bukan total biaya tetap.
- `biaya_var`: biaya variabel per unit ±10% (tambahan sesuai kontrak Gold).

Baseline adalah median Q kandidat untuk satu jenis usaha/kabupaten,
bukan jumlah Q dari lokasi alternatif. Biaya awal/tetap serta harga
harus sama dalam satu grup dan konsisten dengan referensi CSV.
Referensi saat ini untuk Kota Bandung. Q P2 masih simulasi; jika Gold
kelak memakai Q estimasi dari POS, generator ini dapat digunakan
setelah input dan biaya wilayah sesuai. Tidak mengubah sumber POS.

### gold_sensitivitas (usulan aditif untuk review kontrak)

Grain: satu baris per (jenis_usaha, kabupaten, variabel, perubahan_persen).
Lima kolom awal mengikuti kontrak P2; kolom tambahan memenuhi issue #46
dan memberikan konteks perbandingan. Jangan menjumlahkan laba atau
payback lintas skenario. Review perlu dilakukan bersama R3.

| Kolom | Tipe | Makna |
|---|---|---|
| jenis_usaha | VARCHAR | Jenis usaha kanonik |
| kabupaten | VARCHAR | Kabupaten/kota |
| variabel | VARCHAR | harga / penjualan / sewa / biaya_var |
| perubahan_persen | INTEGER | -10 atau +10 |
| balik_modal_realistis | DOUBLE | Bulan pada skenario perubahan, NULL jika tidak balik modal |
| laba_realistis | DOUBLE | Laba aritmetis pada skenario perubahan (Rp/bulan) |
| bep_unit | DOUBLE | BEP skenario (unit/bulan), NULL bila margin tidak positif |
| laba_baseline | DOUBLE | Laba sebelum perubahan (Rp/bulan) |
| balik_modal_baseline | DOUBLE | Lama balik modal sebelum perubahan |
| delta_laba | DOUBLE | Laba skenario dikurangi laba baseline |
| delta_balik_modal | DOUBLE | Payback skenario dikurangi baseline; NULL jika salah satunya NULL |
| q_baseline | DOUBLE | Median Q kandidat (unit/bulan) |
| q_skenario | DOUBLE | Q setelah perubahan (unit/bulan) |
| n_sel | BIGINT | Jumlah sel kandidat pada baseline |
| catatan | VARCHAR | Keterangan laba positif, belum balik modal, atau margin tidak positif |

Fungsi lama `bep()` mengembalikan laba NULL untuk margin tidak positif
sesuai spesifikasi awal; pada analisis sensitivitas kerugian aritmetis
tetap dihitung agar efek perubahan dapat dibandingkan, sedangkan BEP
dan payback tetap NULL. Fungsi lama tidak diubah.

### Hasil pengujian lokal

Snapshot Silver dan biaya revisi P2: 184 H3, 12 jenis, 2.208 kandidat,
3.127 usaha OSM. Pengujian terhadap fungsi P2 dan fungsi tambahan P3
menghasilkan **35 tes lulus**. Materialisasi menghasilkan 96 baris
(12 grup × 4 variabel × 2 arah), termasuk 82 nilai payback NULL dan
14 nilai payback terisi; kelima tabel Gold awal tetap identik.

Contoh baseline pangkas rambut pada snapshot simulasi: Q median 261,5
layanan per bulan (median bisa pecahan), laba Rp3.389.867, payback 2,95
bulan. Sewa +10% menghasilkan laba Rp3.139.867 dan payback 3,18 bulan;
harga -10% menghasilkan laba Rp2.213.117 dan payback 4,52 bulan.
Tidak boleh diperlakukan sebagai proyeksi penjualan aktual.

## Menjalankan dan integrasi

```bash
python -m pytest tests/test_keuangan.py tests/test_keuangan_p3.py -q
python -m pipeline.gold.sensitivitas_gold \
    --input data/gold/gold_silver.duckdb \
    --biaya data/referensi/biaya_usaha_demo.csv \
    --output data/gold/gold_p3_keuangan.duckdb
```

Workflow `.github/workflows/dev2-keuangan-p3.yml` menjalankan tes pada
push ke branch `feature/r2-keuangan-p3` dan pull request ke develop.
Pada push, workflow juga menghasilkan artifact `gold-p3-keuangan`
dengan menggunakan pipeline Silver P2 yang telah tersedia.
Workflow mengandalkan secret `SILVER_DRIVE_URL` dan snapshot P2 yang
sudah digunakan workflow sebelumnya. Jika Silver berubah, sesuaikan
pipeline input dan referensi biaya dengan tim, jangan memaksa total lama.

Gunakan mode read-only di R3:

```sql
SELECT variabel, perubahan_persen, laba_baseline, laba_realistis,
       balik_modal_baseline, balik_modal_realistis, catatan
FROM gold_sensitivitas
WHERE jenis_usaha = ? AND kabupaten = ?
ORDER BY variabel, perubahan_persen;
```

Status: tes lokal lulus, menunggu commit dan validasi GitHub Actions
pada repo aktual, serta review kontrak dan integrasi aplikasi R3.
FP-Growth, pengembangan skor multi-resolusi dan integrasi POS tidak
termasuk ruang lingkup issue #45 dan #46 ini.
