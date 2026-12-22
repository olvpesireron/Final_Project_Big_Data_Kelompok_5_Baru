# Pengujian login lima role - Progres 3

Jalankan dari folder utama proyek: `python -m streamlit run app/main.py`.
Database akun SQLite lokal dibuat atau diperbarui tanpa menghapus akun W2.
Password akun demo awal: `TitikRintis!2026` (hanya untuk pengujian lokal).
Gunakan password berbeda untuk penggunaan nyata.

| Username | Role | Navigasi utama yang diizinkan |
| --- | --- | --- |
| admin | Administrator | Wizard, peta, produk, BEP, pemantauan, pipeline |
| pengusaha | Calon Pengusaha | Wizard, peta, produk, BEP, rencana sendiri |
| pendamping | Pendamping UMKM | Wizard, peta, produk, BEP, rencana yang dibagikan |
| analis | Analis Dinas | Wizard, peta, produk, BEP (lihat), pemantauan |
| pembiayaan | Lembaga Pembiayaan | Beranda, rencana yang dibagikan |

Semua akun memiliki Beranda, logout dan perubahan password. Halaman rencana
masih berupa placeholder sesuai jadwal W4. Penyimpanan, berbagi, catatan,
status kelayakan dan pembatasan kueri per pemilik/penerima akan diuji ketika
fitur rencana usaha dibuat. Halaman Produk dan Harga serta pemantauan wilayah
juga masih menunggu implementasi fitur.

## Mengenal lima role

Role adalah peran pengguna di aplikasi. Role menentukan menu yang dapat
dibuka dan tindakan yang diperbolehkan setelah login.

### 1. Administrator (admin)

Administrator bertugas menjaga aplikasi, akun, dan kualitas data agar
pengguna lain dapat menggunakannya dengan baik.

- Menu: Beranda, Wizard Rekomendasi, Peta Peluang, Produk dan Harga,
  Kalkulator Modal dan BEP, Pemantauan Wilayah, serta Pipeline dan Kualitas Data.
- Hubungan: memastikan sumber data Gold dan sistem aplikasi siap dipakai oleh
  calon pengusaha, pendamping, analis, dan lembaga pembiayaan.
- Batas akses: tidak dapat melihat rencana usaha pribadi pengguna.
- Pengelolaan akun, biaya dan audit merupakan hak admin yang akan dilengkapi
  pada tahapan pengembangan berikutnya.

### 2. Calon Pengusaha (pengusaha)

Calon pengusaha adalah pengguna utama yang ingin membuka atau
mengembangkan usaha tetapi masih bingung memilih jenis usaha dan lokasi.

- Menu: Beranda, Wizard Rekomendasi, Peta Peluang, Produk dan Harga,
  Kalkulator Modal dan BEP, serta Rencana Usaha Saya.
- Contoh: pengguna memiliki modal Rp30 juta dan ingin membuka usaha kuliner
  di Bandung. Wizard menampilkan kandidat yang sesuai, kemudian kalkulator
  membantu memperkirakan laba dan balik modal.
- Hubungan: pada tahap rencana usaha, pengusaha bisa membagikan rencana
  miliknya kepada pendamping untuk memperoleh masukan atau lembaga pembiayaan
  untuk mengajukan penilaian kelayakan.
- Batas akses: hanya boleh membaca dan menyimpan rencana usaha miliknya sendiri.
  Tidak boleh melihat rencana milik pengguna lain atau mengelola sistem.

### 3. Pendamping UMKM (pendamping)

Pendamping UMKM membantu calon pengusaha memahami hasil rekomendasi
dan memperbaiki rencana usahanya.

- Menu: Beranda, Wizard Rekomendasi, Peta Peluang, Produk dan Harga,
  Kalkulator Modal dan BEP, serta Rencana Usaha Saya (akses rencana klien).
- Contoh: membantu klien membandingkan lokasi usaha dan memperkirakan
  biaya atau jumlah penjualan yang diperlukan agar mencapai titik impas.
- Hubungan: menerima rencana yang dibagikan oleh calon pengusaha dan
  memberikan catatan atau saran ketika fitur rencana usaha tersedia.
- Batas akses: hanya boleh membaca rencana yang dibagikan kepadanya.
  Tidak boleh mengakses rencana pribadi yang belum dibagikan, mengubah
  rencana milik klien, atau menentukan status pembiayaan.

### 4. Analis Dinas (analis)

Analis Dinas memantau kondisi dan peluang usaha suatu wilayah untuk
keperluan analisis atau perencanaan program UMKM.

- Menu: Beranda, Wizard Rekomendasi, Peta Peluang, Produk dan Harga,
  Kalkulator Modal dan BEP (hanya melihat), serta Pemantauan Wilayah.
- Contoh: melihat sebaran peluang usaha di Bandung dan membandingkan
  kecamatan berdasarkan data agregat yang tersedia.
- Hubungan: menggunakan hasil pengolahan Gold yang disiapkan tim data
  untuk memahami kondisi wilayah secara keseluruhan.
- Batas akses: tidak boleh mengakses rencana usaha pribadi. Pada kalkulator,
  nilai acuan dapat dilihat tetapi inputnya tidak dapat diedit.

### 5. Lembaga Pembiayaan (pembiayaan)

Lembaga Pembiayaan membantu menilai rencana usaha yang diajukan
calon pengusaha sebagai bahan pertimbangan pembiayaan.

- Menu: Beranda dan Rencana Usaha Saya (akses rencana yang diajukan).
- Contoh: ketika fitur berbagi sudah tersedia, lembaga dapat membaca
  perkiraan modal, laba, dan balik modal pada rencana yang diterimanya.
- Hubungan: calon pengusaha mengajukan rencana, lembaga menilai kelayakannya
  dan nantinya dapat memberikan status pada rencana tersebut.
- Batas akses: hanya boleh membaca rencana yang dibagikan kepadanya.
  Tidak memiliki akses ke wizard, peta, produk, kalkulator, atau pipeline.
  Penilaian aplikasi merupakan bahan pertimbangan, bukan keputusan kredit final.

## Ringkasan akses menu

| Menu | Admin | Pengusaha | Pendamping | Analis | Pembiayaan |
| --- | --- | --- | --- | --- | --- |
| Beranda | Ya | Ya | Ya | Ya | Ya (ringkasan role) |
| Wizard Rekomendasi | Ya | Ya | Ya | Ya | Tidak |
| Peta Peluang | Ya | Ya | Ya | Ya | Tidak |
| Produk dan Harga | Ya | Ya | Ya | Lihat | Tidak |
| Kalkulator Modal dan BEP | Ya | Ya | Ya | Lihat | Tidak |
| Rencana Usaha Saya | Tidak | Milik sendiri | Dibagikan | Tidak | Dibagikan |
| Pemantauan Wilayah | Ya | Tidak | Tidak | Ya | Tidak |
| Pipeline dan Kualitas Data | Ya | Tidak | Tidak | Tidak | Tidak |
| Ganti password dan logout | Ya | Ya | Ya | Ya | Ya |

Kolom rencana usaha menunjukkan target batas akses ketika fitur tersebut
sudah memiliki data dan mekanisme berbagi. Pada P3, menu tersebut masih
menampilkan informasi sesuai role tanpa membaca isi rencana pengguna.

## Hubungan antar-role

```text
Administrator
  Menjaga sistem dan kualitas Gold
                  |
                  v
Calon Pengusaha -----> Pendamping UMKM
  Menyusun rencana     Memberi saran atas rencana yang dibagikan
         |
         +-----------> Lembaga Pembiayaan
                       Menilai rencana yang diajukan

Analis Dinas
  Memantau data agregat wilayah dari Gold
```

Contoh alur penggunaan pada tahap pengembangan rencana usaha:

1. Calon pengusaha menggunakan wizard untuk memilih kandidat usaha dan BEP.
2. Calon pengusaha menyimpan rencana miliknya sendiri dan memilih pihak yang
   akan menerima rencana tersebut.
3. Pendamping membantu memberi catatan. Lembaga Pembiayaan dapat menilai
   rencana yang dikirim kepadanya.
4. Analis Dinas melihat ringkasan kondisi wilayah tanpa membuka rencana pribadi.
5. Administrator menjaga data dan sistem agar tetap dapat digunakan.

Pada P3, alur yang sudah dapat dicoba adalah login, navigasi sesuai role,
wizard, peta, kalkulator sesuai hak akses, perubahan password dan logout.
Alur berbagi dan penilaian rencana akan menjadi bagian pengembangan berikutnya.

## Uji manual

1. Login setiap username, periksa role yang tercantum di sidebar.
2. Pastikan pembiayaan tidak melihat wizard, peta, produk, atau kalkulator.
3. Pastikan pengusaha tidak membuka pipeline dan admin tidak melihat rencana pribadi.
4. Login analis, buka kalkulator, pastikan input tidak dapat diedit.
5. Klik Logout, pastikan aplikasi kembali ke login. Ulangi dengan akun berbeda.
6. Biarkan sesi tanpa interaksi selama 30 menit. Pemeriksaan berkala setiap
   15 detik akan mengembalikan aplikasi ke login setelah kedaluwarsa.
7. Uji perubahan password dengan akun demo pengujian.

## Uji otomatis

`python -m pytest tests/test_auth.py tests/test_roles.py -q`

Uji mencakup pembuatan lima akun, hash Argon2id, role, penguncian akun,
guard akses, logout, batas timeout tanpa memperpanjang sesi, dan perubahan password.
Database pengujian menggunakan direktori sementara.
