# Wireframe Progres 1 — TitikRintis

Rancangan low-fidelity aplikasi rekomendasi usaha UMKM. Seluruh angka dan isi contoh merupakan ilustrasi, bukan hasil pengolahan data aktual. Warna dan gambar final belum diperlukan pada Progres 1.

## 1. Login

```text
+------------------------------------------------------------+
|                        TitikRintis                         |
|              Temukan peluang usaha UMKM                    |
|                                                            |
| Username / email : [                                    ] |
| Password         : [                                    ] |
|                       [ Masuk ]                            |
| Pesan validasi: [ jika login gagal ]                       |
+------------------------------------------------------------+
```

Menu setelah login disesuaikan dengan matriks hak akses lima role pada `docs/hak_akses.md`.

## 2. Beranda dan Navigasi

```text
+----------------------+-------------------------------------+
| TitikRintis          | Selamat datang, [Nama pengguna]     |
| [Role pengguna]      | Temukan peluang usaha sesuai modal  |
|----------------------|-------------------------------------|
| > Beranda            | [12 jenis usaha] [Wilayah studi]    |
|   Rekomendasi        | [Rencana tersimpan]                 |
|   Peta Peluang       |                                     |
|   Kalkulator BEP     | [ Mulai Rekomendasi ]               |
|   Rencana Usaha      | [ Buka Rencana Tersimpan ]          |
|                      |                                     |
|   Keluar             | Mode data: [Online / Offline]       |
+----------------------+-------------------------------------+
```

Sidebar digunakan secara konsisten pada halaman setelah login. Menu dan tindakan mengikuti hak akses pengguna.

## 3. Wizard Rekomendasi

### Langkah 1 — Modal

```text
+------------------------------------------------------------+
| Wizard Rekomendasi                                         |
| [1 Modal] --- 2 Minat --- 3 Wilayah --- 4 Hasil             |
|                                                            |
| Berapa modal maksimal yang tersedia?                       |
| Modal maksimal: Rp [                                    ] |
|                                                            |
| [ Batal ]                                 [ Selanjutnya ] |
+------------------------------------------------------------+
```

### Langkah 2 — Minat

```text
+------------------------------------------------------------+
| 1 Modal --- [2 Minat] --- 3 Wilayah --- 4 Hasil             |
| Pilih kategori usaha:                                     |
| ( ) Kuliner    ( ) Jasa    ( ) Ritel                       |
|                                                            |
| [ Kembali ]                               [ Selanjutnya ] |
+------------------------------------------------------------+
```

### Langkah 3 — Wilayah

```text
+------------------------------------------------------------+
| 1 Modal --- 2 Minat --- [3 Wilayah] --- 4 Hasil             |
| Provinsi   : [ Pilih provinsi                          v ] |
| Kabupaten  : [ Pilih kabupaten/kota                    v ] |
| Kecamatan  : [ Semua / pilih kecamatan                 v ] |
| Ringkasan: [Modal] | [Minat] | [Wilayah]                    |
| [ Kembali ]                        [ Cari Rekomendasi ]   |
+------------------------------------------------------------+
```

Validasi modal positif dan pilihan wilayah yang tersedia. Input risiko dari rancangan lama ditunda karena indikator risiko belum ditetapkan dalam metode A2.

## 4. Hasil Rekomendasi

```text
+------------------------------------------------------------+
| Hasil Rekomendasi                                          |
| Modal <= Rp30 juta | Kuliner | [Wilayah]                    |
| [ Ubah Filter ]        Urutkan: [ Skor tertinggi       v ] |
|------------------------------------------------------------|
| 1. Kedai Kopi                                Skor: 92/100 |
| Lokasi: [Kecamatan / sel H3]                               |
| Modal: Rp25 juta | Estimasi balik modal: 8,3 bulan          |
| Produk awal: [Daftar produk rekomendasi]                    |
| [ Lihat Peta ] [ Hitung BEP ] [ Pilih Usaha ]               |
|------------------------------------------------------------|
| 2. Warung Makan                              Skor: 86/100 |
| Lokasi: [Kecamatan / sel H3]                               |
| Modal: Rp20 juta | Estimasi balik modal: 12 bulan           |
| Produk awal: [Daftar produk rekomendasi]                    |
| [ Lihat Peta ] [ Hitung BEP ] [ Pilih Usaha ]               |
+------------------------------------------------------------+
```

Hasil hanya menampilkan usaha yang memenuhi modal maksimal, minat, dan wilayah. Jika tidak ada hasil, tampilkan pesan dan tombol ubah filter. Skor merupakan indikator peluang, bukan probabilitas keberhasilan usaha. Produk awal dan aturan asosiasi mengikuti keluaran Gold Developer 2.

## 5. Peta Peluang

```text
+------------------------------------------------------------+
| Peta Peluang Usaha               Mode: [Online / Offline] |
| Wilayah [ v ]  Jenis usaha [ v ]  Tingkat wilayah [ v ]     |
| [ ] Tampilkan pesaing                                     |
|-----------------------------------+------------------------|
|                                   | Ringkasan wilayah      |
|            AREA PETA              | Rata-rata skor: 42     |
|                                   | Skor tertinggi: 90     |
|       Sel H3 / batas wilayah      | Jumlah hotspot: 1     |
|       dan titik pesaing           | Rasio hotspot: 20%     |
|                                   | Sel terbaik: [H3 ID]   |
|                                   | [ Lihat Sel Terbaik ]  |
|-----------------------------------+------------------------|
| Legenda: rendah / sedang / tinggi                          |
| Detail sel: skor, pesaing, kecamatan, jenis usaha          |
| (c) OpenStreetMap contributors                             |
+------------------------------------------------------------+
```

Tingkat wilayah: H3 resolusi 8, H3 resolusi 6, atau kabupaten/kota. Ringkasan A2 ditampilkan pada tingkat agregasi; detail sel ditampilkan saat sel dipilih. Contoh ringkasan memakai lima skor 90, 20, 30, 40, 30 dengan ambang hotspot sementara 80. Sel terbaik pada ringkasan umum belum tentu memenuhi batas modal pengguna; rekomendasi yang dipilih harus tetap divalidasi terhadap filter modal. Peta offline menggunakan data spasial Gold lokal yang tersedia, bukan unduhan massal ubin OSM. Jika data pesaing tidak tersedia, tampilkan keterangan. Integrasi ringkasan A2 dan titik pesaing mengikuti kontrak Gold yang disepakati.

## 6. Kalkulator Modal dan BEP

```text
+------------------------------------------------------------+
| Kalkulator Modal dan BEP                                   |
| Jenis usaha: [Kedai Kopi]  Wilayah: [Wilayah terpilih]      |
|-----------------------------------+------------------------|
| Modal awal (Rp)    [25.000.000]   | Hasil realistis        |
| Harga jual/unit    [    15.000]   | BEP: 625 unit/bulan    |
| Biaya variabel/unit[     7.000]   | Laba: Rp3 juta/bulan   |
| Biaya tetap/bulan  [ 5.000.000]   | Balik modal: 8,3 bulan |
| Penjualan unit/bln [     1.000]   |                        |
| [ Hitung BEP ] [ Reset ]          |                        |
|-----------------------------------+------------------------|
| Skenario      | Penjualan | Laba/bulan | Balik modal       |
| Pesimistis    | [hasil]   | [hasil]    | [hasil]           |
| Realistis     | 1.000     | Rp3 juta   | 8,3 bulan         |
| Optimistis    | [hasil]   | [hasil]    | [hasil]           |
|                       [ Gunakan dalam Rencana Usaha ]      |
+------------------------------------------------------------+
```

Input awal dapat diisi dari rekomendasi Gold dan disesuaikan pengguna. Faktor skenario mengikuti model Developer 2. Jika harga tidak melebihi biaya variabel, tampilkan peringatan BEP tidak tercapai dengan asumsi tersebut; jika laba tidak positif, jangan tampilkan estimasi balik modal positif. BEP unit berbeda dari waktu pengembalian modal.

## 7. Rencana Usaha Saya

```text
+------------------------------------------------------------+
| Rencana Usaha Saya                                         |
| Nama rencana: [                                        ]  |
|------------------------------------------------------------|
| Ringkasan usaha          | Rekomendasi produk             |
| Jenis: [Jenis usaha]      | [Produk awal dari Gold]        |
| Lokasi: [Wilayah / H3]    | [Aturan asosiasi jika ada]     |
|---------------------------+--------------------------------|
| Potensi lokasi            | Ringkasan keuangan             |
| Skor: [Skor sel]          | Modal: [Rp]                    |
| Pesaing: [Jumlah]         | BEP: [Unit/bulan]              |
| Aksesibilitas: [Detail]   | Laba dan balik modal:          |
|                           | [Tiga skenario]                |
|------------------------------------------------------------|
| Catatan / asumsi: [                                     ]  |
| [ Simpan ]       [ Bagikan ]        [ Unduh PDF ]          |
+------------------------------------------------------------+
```

Informasi berasal dari rekomendasi yang dipilih dan hasil kalkulator terbaru. Simpan, bagikan, dan unduh mengikuti hak akses. Jika informasi belum tersedia, pengguna diarahkan kembali ke halaman terkait.

## 8. Alur Penggunaan

```text
Login -> Beranda -> Wizard (Modal -> Minat -> Wilayah)
                           |
                           v
                   Hasil Rekomendasi
                     |           |
                     v           v
                Peta Peluang   Kalkulator BEP
                     |           |
                     +-----+-----+
                           v
                     Rencana Usaha
                           |
                           v
                  Simpan / Bagikan / PDF
```

Pengguna dapat kembali ke halaman sebelumnya atau menggunakan sidebar. Pilihan usaha dan lokasi diteruskan ke halaman terkait agar tidak perlu memasukkan ulang data.

## 9. Catatan Progres 1

- Empat rancangan utama tetap dipertahankan: wizard, peta, kalkulator BEP, dan rencana usaha.
- Beranda, hasil rekomendasi, wizard bertahap, dan ringkasan hotspot merupakan usulan penyempurnaan desain.
- Aplikasi dirancang membaca Gold melalui adapter data, bukan Bronze atau Silver secara langsung.
- Parameter A2, kolom Gold tambahan, model skenario, dan hak akses perlu disepakati dengan developer terkait.
- Rancangan ini belum merupakan implementasi Streamlit atau hasil pengujian aplikasi.
