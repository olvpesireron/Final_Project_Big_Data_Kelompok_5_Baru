# Kebutuhan Aplikasi

## 1. Masalah pengguna

Calon pengusaha UMKM sering menentukan jenis usaha dan lokasi hanya berdasarkan perkiraan. Aplikasi ini membantu pengguna membuat keputusan awal menggunakan data peta, data transaksi, serta referensi biaya.

Hasil aplikasi adalah **perkiraan berbasis data, bukan jaminan keuntungan**.

## 2. Lima pertanyaan pengguna

1. Usaha apa yang sesuai dengan modal dan minat saya?
2. Di wilayah mana usaha tersebut memiliki peluang yang baik?
3. Produk apa yang dapat dijual dan berapa harga awalnya?
4. Berapa modal awal serta biaya bulanan yang diperlukan?
5. Kapan usaha dapat mencapai titik impas atau BEP?

## 3. Input pada wizard rekomendasi

Pengguna mengisi:

- Modal maksimal yang tersedia.
- Minat usaha: kuliner, jasa, atau ritel.
- Wilayah yang ingin dilihat.
- Toleransi risiko: rendah, sedang, atau tinggi.

## 4. Output aplikasi

Aplikasi menampilkan lima rekomendasi. Setiap rekomendasi berisi:

- Jenis usaha.
- Lokasi: kecamatan dan sel peta H3.
- Skor peluang.
- Modal awal.
- Estimasi laba bulanan.
- BEP dan lama balik modal untuk skenario pesimis, realistis, dan optimis.
- Produk awal serta harga rekomendasi.

## 5. Halaman aplikasi

1. Beranda.
2. Wizard Rekomendasi.
3. Peta Peluang.
4. Produk dan Harga.
5. Kalkulator Modal dan BEP.
6. Rencana Usaha Saya.
7. Pemantauan Wilayah.
8. Pipeline dan Kualitas Data.

## 6. Batas kinerja dan data

- Aplikasi ditargetkan terbuka dalam waktu maksimal 30 detik pada laptop dengan RAM 8 GB.
- Rekomendasi ditargetkan muncul dalam waktu maksimal 3 detik.
- Aplikasi hanya membaca data Gold dari `gold.duckdb` atau PostgreSQL.
- Aplikasi tidak membaca data Bronze atau Silver secara langsung.
- Peta harus menampilkan atribusi `© OpenStreetMap contributors`.
- Jika internet tidak tersedia, aplikasi menggunakan peta vektor lokal dan menampilkan pesan `Mode offline: peta tanpa latar`.
