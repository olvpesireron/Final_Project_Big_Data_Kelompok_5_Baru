# Ide Invensi – Skor Peluang Usaha Multi-Resolusi untuk Rekomendasi Offline

> **RAHASIA – jangan dipublikasikan sebelum diajukan ke DJKI dan disetujui dosen.**
> Repositori harus tetap privat (soal, bagian C dan A2).

| | |
|---|---|
| Status | Draf Progres 1 (Rabu, 9 Desember 2026), tag `progress-W1` |
| Pemilik dokumen | Developer 2 – Geo & Business Analytics Engineer (R2.3) |
| Metode yang diusulkan | **R2.3(a) Skor peluang multi-resolusi**, dengan unsur R2.3(c) sebagai klaim turunan |
| Persetujuan dosen | ✅ Disetujui oleh Pak Bakti Siregar pada 23 Desember 2026 melalui WhatsApp untuk dilanjutkan. |
| Nama aplikasi | `<isi nama aplikasi>` |

---

## 1. Judul kerja

Metode dan sistem untuk meringkas data spasial berindeks sel heksagonal menjadi statistik aditif multi-resolusi
sehingga skor peluang usaha, modal, dan titik impas (BEP) dapat dihitung pada perangkat tanpa koneksi internet
dan tanpa membaca data titik.

## 2. Bidang teknik

Pengolahan data geografis berskala besar (G06F 16/29), sistem pendukung keputusan lokasi usaha
(G06Q 10/04, G06Q 30/02). *Kode klasifikasi masih perlu diverifikasi saat penelusuran.*

## 3. Masalah teknis

1. Data sumber (tempat usaha, bangunan, jalan OSM, dan jutaan transaksi) berukuran jutaan baris. Menghitung skor
   peluang langsung dari titik tidak mungkin dilakukan di laptop pengguna (RAM 8 GB) dalam waktu jawab ≤ 3 detik.
2. Skor peluang biasanya berupa rasio (pesaing per bangunan, omzet per pesaing). Rasio **tidak aditif**, jadi tidak
   bisa dijumlahkan dari sel kecil ke sel besar atau ke kabupaten tanpa menimbulkan kesalahan.
3. Pengguna ingin menjawab pada tingkat yang berbeda (kecamatan, kabupaten, sel peta) dengan filter yang berubah-ubah
   (modal maksimum, minat). Hasil yang sudah dihitung penuh untuk semua kombinasi filter membuat berkas membengkak.
4. Aplikasi harus berjalan offline, sehingga semua perhitungan harus selesai dari satu berkas lokal yang kecil.

## 4. Solusi (ringkas)

1. **Statistik cukup aditif per sel resolusi 8.** Untuk setiap sel H3 resolusi 8 disimpan hanya komponen yang bisa
   dijumlahkan: jumlah pesaing per jenis usaha, jumlah dan luas bangunan, panjang jalan per kelas, omzet dan jumlah
   transaksi UMKM mitra. Tidak ada rasio yang disimpan (selaras dengan `docs/kontrak_gold.md`).
2. **Roll-up hierarkis.** Komponen yang sama dijumlahkan ke sel induk resolusi 6 (`h3.cell_to_parent`) dan ke
   kabupaten, sehingga ketiga tingkat konsisten secara konstruksi (jumlah anak = nilai induk).
3. **Skor dihitung saat kueri**, bukan disimpan penuh. Rumus skor mengambil komponen aditif pada tingkat yang diminta,
   menggabungkan sel dan cincin tetangganya (`h3.grid_disk`) dengan bobot jarak dan akses jalan (klaim turunan),
   lalu menyaringnya dengan modal awal dan biaya dari tabel referensi sehingga tiap rekomendasi punya modal dan BEP.
4. **Satu berkas portable.** Seluruh hasil dimuat ke satu berkas DuckDB read-only yang dibaca aplikasi offline.
5. **Uji invarian konsistensi** (jumlah anak = induk, total di `gid = 7` sama dengan Silver) menjadi bagian metode
   untuk menjamin ringkasan tidak mengubah hasil.

### Diagram alir

```mermaid
flowchart TD
    A[Silver: tempat usaha, bangunan, jalan, omzet per jam] --> B[Beri ID sel H3 resolusi 8]
    B --> C[Agregasi statistik aditif per sel res 8]
    C --> D[Roll-up ke sel induk res 6]
    C --> E[Roll-up ke kabupaten]
    D --> F[(gold.duckdb read-only)]
    E --> F
    C --> F
    G[Referensi biaya: modal, biaya tetap, harga] --> F
    F --> H[Kueri pengguna: modal, minat, wilayah]
    H --> I[Hitung skor dari komponen aditif + cincin tetangga]
    I --> J[Hitung modal, BEP, balik modal 3 skenario]
    J --> K[5 rekomendasi di aplikasi offline]
    C -. uji invarian jumlah .-> L{Konsisten dengan Silver?}
    D -. uji invarian jumlah .-> L
```

## 5. Efek teknis yang akan diukur

Pengukuran diulang 3 kali dan dirata-ratakan (soal R2.3 langkah 5). Angka di bawah adalah **target hipotesis**,
bukan hasil. Hasil aktual dicatat di `docs/hki/metode.md`.

| Ukuran | Cara ukur | Pembanding | Target hipotesis |
|---|---|---|---|
| Ukuran data yang dibaca aplikasi | ukuran berkas gold.duckdb vs Parquet Silver (titik) | hitung dari titik | turun ≥ 90% |
| Waktu jawab rekomendasi | median dan persentil 95 dari 30 kueri, laptop RAM 8 GB | hitung dari titik (Spark/DuckDB lokal) | ≤ 3 detik, jauh lebih cepat dari pembanding |
| Memori puncak | `psutil` / `/usr/bin/time -v` | hitung dari titik | lebih rendah |
| Kesesuaian hasil | tumpang-tindih top-5 sel dan korelasi peringkat (Spearman) antara skor ringkasan dan skor dari titik | skor dari titik (acuan) | tumpang-tindih tinggi, galat jumlah = 0 |
| Kualitas rekomendasi | ketepatan terhadap omzet UMKM mitra yang disembunyikan (data uji) | baseline "urut jumlah bangunan" | lebih baik pada ≥ 1 ukuran |

## 6. Hasil penelusuran awal (≥ 5 dokumen, target 10+)

**Penting:** entri di bawah diambil dari hasil pencarian web (cuplikan halaman). Sebelum dipakai sebagai dokumen
resmi, buka tiap tautan di PDKI, Google Patents, atau Espacenet, lalu lengkapi nomor resmi, tanggal, kode CPC, dan isi
klaim 1. Kolom *Verifikasi* diisi saat itu. Versi lengkap masuk ke `docs/hki/penelusuran.xlsx` (tenggat Progres 5).

| No | Nomor / sumber | Judul | Pemilik / tahun | Fitur yang mirip | Perbedaan dengan metode kami | Verifikasi |
|---|---|---|---|---|---|---|
| 1 | US 12,061,784 B2 (Google Patents) | Generating aggregate data geospatial grid cells for encoding in vector tiles | Oracle, diajukan 2022 | Agregasi titik ke sel H3 pada beberapa resolusi, sel halus dijumlahkan ke sel kasar | Tujuan visualisasi tile peta, bukan skor peluang usaha. Tidak ada komponen aditif untuk skor, modal, BEP, dan tidak menjawab kueri rekomendasi offline | ☐ |
| 2 | US 12,346,352 B2 | Geospatial data analytics and visualization platform | Foursquare Labs (asal Unfolded), diajukan 2021 | Grid heksagonal hierarkis, agregasi sel, cincin sel | Platform analitik dan visualisasi umum. Tidak ada skor peluang usaha dengan filter modal dan BEP | ☐ |
| 3 | US 9,009,177 B2 | Recommending points of interests in a region | Microsoft, prioritas 2009 | Rekomendasi wilayah dengan partisi grid dan frekuensi kategori | Untuk wisata/POI, tidak hierarkis multi-resolusi, tidak menghitung modal dan BEP, tidak offline | ☐ |
| 4 | US 2014/0279196 A1 | System and methods for providing spatially segmented recommendations | (pemilik perlu dicek), 2014 | Data disegmentasi ke sel grid, item di sel dan sel tetangga dinilai | Rekomendasi venue untuk pengguna, bukan seleksi lokasi usaha, tanpa roll-up aditif | ☐ |
| 5 | US 2012/0084118 A1 | Sales prediction for a new store based on on-site market survey data and high resolution geographical information | Bai et al., 2012 | Estimasi permintaan toko baru dari aksesibilitas dan daya tarik | Bergantung survei lapangan dan model prediksi, tanpa agregasi multi-resolusi dan tanpa mode offline | ☐ |
| 6 | CA 3026837 | Site selection dengan grid heksagon (skor greenfield dan brownfield) | (pemilik perlu dicek), diajukan 2018 | Heks, skor lokasi, aturan pemilihan situs | Memakai data transaksi lembaga keuangan dan jaringan ritel. Tidak ada ringkasan aditif ke resolusi induk untuk perangkat offline | ☐ |
| 7 | US 12,147,441 B2 | Local business-based recommendations | (pemilik perlu dicek), terbit 2024 | Rekomendasi bisnis lokal dari POI di peta | Personalisasi untuk pengguna akhir (konsumen), bukan peluang usaha untuk calon pengusaha | ☐ |
| 8 | US 9,311,350 | Central place indexing systems | (pemilik perlu dicek) | Struktur data spasial multi-resolusi dengan sel heksagonal | Struktur pengkodean lokasi, bukan metode skor atau rekomendasi | ☐ |
| 9 | arXiv:1908.07753 (non-paten) | GeoBlocks: query-cache accelerated data structure for spatial aggregation over polygons | Winter dkk., 2019 | Pra-agregasi pada sel grid dengan galat terbatas | Struktur data untuk kueri poligon sembarang, tanpa skor peluang usaha, modal, BEP | ☐ |
| 10 | CARTO blog (non-paten) | How to build a revenue prediction model with CARTO & BigQuery | CARTO | Sel H3 + jumlah pesaing + tetangga KRING ukuran 2 dengan fungsi peluruhan | **Paling dekat dengan unsur (c).** Berjalan di gudang data cloud (BigQuery), bukan satu berkas offline, tanpa roll-up multi-resolusi dan tanpa modal/BEP | ☐ |
| 11 | Snowflake guide (non-paten) | Retail Catchment Analysis with Overture Maps | Snowflake/CARTO | Hitung pesaing dan kepadatan alamat per sel H3, UI Streamlit + pydeck | Butuh cloud dan internet, hitung dari data titik, tidak ada ringkasan aditif atau rekomendasi modal | ☐ |

### Penilaian jujur terhadap kebaruan

- Menggabungkan **H3 hierarkis dan agregasi** sudah dikenal (nomor 1, 2, 9). Mengklaim itu saja akan ditolak.
- **Cincin tetangga dengan peluruhan jarak** sudah dipakai (nomor 10). Karena itu unsur (c) hanya layak sebagai klaim turunan.
- Hipotesis kebaruan ada pada **kombinasi**: (i) hanya komponen aditif yang disimpan, (ii) skor dan BEP dihitung saat kueri
  pada tingkat resolusi yang dipilih dengan filter modal dan minat, (iii) satu berkas read-only yang dijaga oleh uji invarian
  jumlah, sehingga rekomendasi berjalan offline di laptop. Risiko: pemeriksa dapat menilai kombinasi ini sebagai langkah
  yang mudah ditebak. Efek teknis terukur (bagian 5) adalah pembeda utama, jadi pengukuran harus dibuat serius.
- Tambahan yang bisa memperkuat bila waktu cukup: penanganan teknis sel induk H3 yang tidak persis memuat sel anak
  secara geometris (agregasi memakai `cell_to_parent`, jadi penjumlahan eksak untuk partisi tetapi batas induk hanya aproksimasi).

## 7. Arah klaim (hanya kerangka, rumusan final pada Progres 6)

- **Klaim 1 (metode, mandiri):** Suatu metode untuk menyajikan rekomendasi usaha pada perangkat tanpa koneksi, terdiri
  dari: memberi ID sel heksagonal resolusi pertama pada titik tempat usaha, bangunan, dan transaksi; mengagregasi
  komponen aditif per sel; menjumlahkan komponen itu ke sel induk resolusi kedua dan ke wilayah administratif;
  menyimpan hanya komponen aditif dalam satu berkas basis data baca-saja; dan pada saat kueri menghitung skor dari
  komponen aditif pada tingkat yang diminta, disaring modal awal dan biaya yang dimiliki pengguna.
- **Klaim 2 (sistem, mandiri):** sistem dengan prosesor, memori, dan berkas basis data yang dikonfigurasi menjalankan
  langkah klaim 1.
- **Klaim turunan (calon):** (3) komponen mencakup pesaing per jenis usaha, bangunan, panjang jalan; (4) skor memakai
  cincin tetangga `grid_disk` dengan bobot jarak dan akses jalan; (5) uji invarian jumlah anak sama dengan induk sebelum
  berkas dimuat; (6) nilai di luar dimensi sah diisi NULL, bukan nol; (7) BEP tiga skenario Q × 0,7 / 1 / 1,2.
- Catatan: rumus BEP dan aturan memilih usaha adalah metode bisnis dan **tidak diklaim sendirian** (soal A2).
  Data OSM milik kontributor OSM dan tidak termasuk klaim.

## 8. Dampak ke kontrak Gold dan pembagian tugas

- `gold_skor_wilayah` (tentatif di `docs/kontrak_gold.md`) menjadi definitif bila metode (a) disetujui: grain
  (tingkat = `h3_6` atau `kabupaten`, kode_wilayah, jenis_usaha), berisi komponen aditif, bukan skor jadi.
- Perubahan kontrak Gold **wajib lewat pull request yang disetujui ketiga developer** (aturan B.7).
- R1 menyediakan indeks `h3_8`, `h3_6`, dan wilayah per sel di Silver. R3 membaca `gold_rekomendasi` dan tabel ringkasan
  di DuckDB.

## 9. Rencana kerja R2.3

| Progres | Rabu | Pekerjaan |
|---|---|---|
| P1 | 9 Des | Dokumen ini, penelusuran ≥ 5, persetujuan dosen |
| P3 | 23 Des | Prototipe skor dan FP-Growth |
| P4 | 30 Des | Metode v1 vs baseline, `docs/hki/metode.md` draf |
| P5 | 6 Jan | Penelusuran ≥ 10 dokumen + `penelusuran.xlsx` |
| P6 | 13 Jan | Evaluasi akhir, draf klaim, dokumen pengungkapan lengkap |
| Hari H | 20 Jan | Dokumen HKI final di `docs/hki/` |

## 10. Pertanyaan untuk dosen

1. Apakah (a) dengan (c) sebagai klaim turunan disetujui, atau sebaiknya murni (a)?
2. Apakah `gold_titik_pesaing` (bukan agregat) boleh ada di Gold untuk peta?
3. Apakah penelusuran di PDKI wajib mencakup paten Indonesia saja atau boleh Google Patents dan Espacenet?
