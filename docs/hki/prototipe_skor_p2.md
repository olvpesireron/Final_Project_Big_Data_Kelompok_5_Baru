# Catatan teknis prototipe skor peluang P2

> **Draf internal tim.** Bukan persetujuan dosen, bukan klaim kebaruan/HKI final.
> Mengacu pada `docs/hki/ide_invensi.md` Progres 1. Jangan dipublikasikan
> sebelum memperoleh persetujuan tim/dosen sesuai ketentuan proyek.

| Informasi | Status |
|---|---|
| Tanggal | 22 Desember 2026 |
| Peran | Developer 2 – Geo & Business Analytics Engineer |
| Branch / PR | `feature/r2-gold-p2` / #36 (menunggu review) |
| Commit prototipe | `95ff5b9` |
| Usulan awal metode | R2.3(a) skor peluang multi-resolusi; unsur R2.3(c) sebagai klaim turunan |
| Persetujuan dosen | Disetujui pada 23 Desember 2026 untuk melanjutkan pengembangan metode R2.3(a). |
| Tahap | Prototipe H3 resolusi 8 dan validasi integritas OSM |

## 1. Tujuan dan ruang lingkup

Aplikasi TitikRintis diharapkan menyaring kandidat usaha menurut modal,
minat, wilayah, dan kondisi kompetisi. Tujuan teknis usulan W1 adalah
memanfaatkan statistik aditif H3 dan DuckDB lokal agar kueri pada
beberapa resolusi dapat dilakukan tanpa membaca kembali data titik.

Pada P2, input yang tersedia dari Dev 1 ialah agregat usaha OSM res8/res6
dan wilayah H3 Kota Bandung. Oleh karena itu, implementasi sementara
menghitung skor dari agregat tersebut, menggunakan cincin tetangga k=1
dengan bobot seragam, serta menyimpan skor per pasangan sel/jenis
untuk pengujian wizard. Ini **belum** implementasi penuh skor
multi-resolusi saat kueri seperti usulan awal.

## 2. Data yang dipakai

| Masukan | Sumber | Peran |
|---|---|---|
| `silver_h3_usaha_agregat` | Silver R1, Parquet | Fakta pesaing per sel H3 res8 dan kategori |
| `silver_h3_res6_usaha_agregat` | Silver R1, Parquet | Validasi penjumlahan res8 ke res6 |
| `silver_wilayah_h3` | Silver R1, Parquet | Cakupan, H3 induk, koordinat, kecamatan |
| CSV referensi biaya revisi | Acuan daring dan estimasi kelompok | Modal, biaya tetap, harga dan biaya variabel |
| Bangunan, akses jalan, POS | Belum tersedia pada snapshot | Tidak digunakan; tidak diisi angka observasi fiktif |

Data usaha OSM adalah aktivitas yang terpetakan. Kelengkapan OSM berbeda
antarwilayah dan kategori, sehingga sedikit pesaing tidak otomatis
menandakan peluang bisnis yang nyata.

## 3. Metode yang benar-benar diimplementasikan

Untuk setiap sel i dan usaha j, tetapkan N(i) sebagai lingkungan
`h3.grid_disk(i, 1)` yang diiris dengan himpunan sel tersedia di Silver.
Dengan P(h,j) sebagai jumlah OSM jenis j di sel h:

```text
A(i)    = jumlah P(h,j) untuk seluruh jenis j dan sel h dalam N(i)
          / banyak sel dalam N(i)
C(i,j)  = jumlah P(h,j) untuk jenis j dan sel h dalam N(i)
          / banyak sel dalam N(i)
M       = max_i ln(1 + A(i))
S(i,j)  = 100 × ln(1 + A(i)) / M / (1 + C(i,j)), jika M > 0
S(i,j)  = 0, jika M = 0
```

Rata-rata mengurangi pengaruh jumlah tetangga yang berbeda di batas
cakupan. Logaritma membatasi dominasi aktivitas yang sangat tinggi.
Pembagi 1+C memberi penalti kompetisi dengan kategori sama tanpa
pembagian nol. Skor relatif 0–100, bergantung pada snapshot/cakupan,
bukan probabilitas sukses. Tidak terdapat bobot jarak atau akses jalan.

Fakta jumlah per sel sendiri digunakan secara terpisah untuk cube dan
rollup. Jumlah pesaing lingkar tetangga di `gold_rekomendasi` bersifat
non-aditif. Penjumlahan baris ring akan menghitung usaha yang sama lebih
dari sekali.

### Alur prototipe

```mermaid
flowchart TD
  A[Silver agregat res8, res6 dan wilayah] --> B[Validasi H3 dan jumlah fakta]
  B --> C[Ring k=1 dalam cakupan Silver]
  C --> D[Proksi aktivitas dan kompetisi]
  D --> E[Skor H3 res8 0-100]
  F[CSV acuan biaya] --> G[Simulasi Q dan BEP 3 skenario]
  E --> G
  B --> H[Cube dan rollup dari fakta per sel]
  G --> I[(Gold DuckDB)]
  H --> I
  I --> J[Wizard dan peta R3]
```

### Estimasi keuangan

Proyeksi menggunakan kapasitas produk contoh per jenis usaha, 26 hari
operasi per bulan dan faktor utilisasi asumsi 0,4 + 0,6 × S/100.
Q tidak dihitung dari BEP dan tidak dipaksa menghasilkan laba positif.
Daftar unit dan kapasitas ada pada `docs/kontrak_gold.md`.
Fungsi `pipeline/gold/keuangan.py` menghitung BEP, laba dan lama
balik modal tiga skenario (0,7 × Q; Q; 1,2 × Q).
Nilai payback pada keadaan rugi/impas tetap NULL. Data Q dan laba
tidak dimasukkan ke agregat omzet POS.

## 4. Bukti implementasi saat ini

Uji lokal pada snapshot yang diterima 15 Desember 2026 dan CSV acuan
22 Desember 2026:

| Pemeriksaan | Hasil |
|---|---:|
| H3 res8 unik | 184 |
| Jenis usaha | 12 |
| Fakta usaha OSM (terhitung sekali) | 3.127 |
| Pasangan H3–jenis | 2.208 |
| Total cube dan rollup | 3.127 masing-masing |
| Skor terisi dan dalam rentang 0–100 | 2.208 |
| Rentang skor | 2,61–100,00 |
| Q simulasi / BEP / laba realistis terisi | 2.208 masing-masing |
| Balik modal realistis terisi | 331 |
| Balik modal realistis NULL | 1.877 |

Validasi konsistensi res8/res6, tes rumus tiga skenario, pengecekan
NULL, dan pembukaan read-only lulus. GitHub Actions Silver Data Audit
run #7 berstatus success berdasarkan bukti layar; angka rinci di tabel
adalah hasil uji lokal. Durasi workflow 47 detik bukan durasi kueri
rekomendasi atau bukti peningkatan kinerja metode.

Hasil uji ini tidak membuktikan keakuratan rekomendasi, kelayakan
finansial, atau kebaruan teknis dibanding karya sebelumnya.

## 5. Rencana finalisasi metode W1 (setelah review dan persetujuan)

1. Pertahankan pilihan (a) skor multi-resolusi sebagai fokus usulan.
   Statistik aditif per sel akan diringkas ke H3 resolusi 6 dan kabupaten,
   tanpa menjumlahkan rasio, skor, atau fakta ring yang tumpang tindih.
2. Tentukan sumber statistik cukup: pesaing, bangunan, jalan, dan agregat
   POS. Hitung skor pada tingkat yang diminta dari komponen aditif;
   susun skema ringkasan bersama Dev 1 dan Dev 3.
3. Untuk unsur turunan (c), rancang bobot jarak dan akses jalan setelah
   data jalan tersedia; evaluasi dampaknya, bukan mengklaim sudah teruji.
4. Estimasi Q dari omzet dan volume UMKM mitra sejenis di lingkungan
   sel, dengan penyesuaian kompetisi serta unit harga yang konsisten.
5. Gunakan kueri offline dengan filter modal, minat, dan wilayah.
   Ukur efek teknis terhadap baseline menghitung dari data titik.

### Desain evaluasi (belum dijalankan)

| Ukuran | Pembanding dan cara uji | Status |
|---|---|---|
| Konsistensi agregat | Jumlah fakta anak res8 = induk res6; grand total cube/rollup sama dengan Silver | Lulus untuk pesaing snapshot P2 |
| Waktu kueri | Hitung dari titik vs dari statistik aditif pada beban kueri identik; 3 kali pengulangan, laporkan mean/median | Belum diukur |
| Ukuran berkas | Bandingkan ukuran sumber titik dengan berkas ringkasan yang diperlukan kueri yang sama | Belum diukur |
| Kesesuaian hasil | Top-5 overlap dan korelasi peringkat untuk perhitungan yang identik | Belum diukur |
| Kualitas estimasi | Baseline jumlah bangunan saja atau proksi sederhana vs metode usulan; validasi menggunakan POS holdout dengan pemisahan data uji | Menunggu bangunan/POS |
| Memori puncak | Penggunaan RAM pada perangkat dan beban kerja yang sama | Belum diukur |

Tidak ada klaim lebih cepat, lebih akurat, atau lebih baru hingga
pengukuran dan penelusuran awal dapat diverifikasi. Target dokumentasi
hasil evaluasi akhir tetap `docs/hki/metode.md` sesuai rencana tim.

## 6. Hal yang perlu direview sebelum pengajuan dosen

- Apakah fokus R2.3(a) dengan unsur (c) sebagai klaim turunan dipertahankan?
- Apakah penerapan skor saat kueri dari statistik aditif memenuhi
  sasaran teknis proyek dan dapat dibandingkan dengan baseline?
- Apakah komponen statistik tambahan untuk res6/kabupaten dan
  `gold_titik_pesaing` disetujui dalam kontrak?
- Apakah ketentuan penggunaan data OSM dan penelusuran karya sebelumnya
  dipenuhi? Dokumen penelusuran W1 masih perlu verifikasi sumber.

Catatan ini melengkapi, bukan mengganti, dokumen ide invensi W1.
