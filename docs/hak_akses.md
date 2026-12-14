# Hak Akses Pengguna

## Lima role aplikasi

| Role | Tugas utama | Batas data |
| --- | --- | --- |
| Administrator | Mengelola akun, role, data Gold, referensi biaya, dan audit log. | Data agregat; tidak membaca isi rencana usaha pengguna. |
| Calon Pengusaha | Menggunakan wizard, peta, kalkulator, menyimpan dan membagikan rencana usaha. | Hanya rencana usaha miliknya. |
| Pendamping UMKM | Membaca dan memberi catatan kepada rencana klien. | Hanya rencana yang dibagikan kepadanya. |
| Analis Dinas | Memantau peluang usaha dan mengekspor laporan agregat wilayah. | Data agregat; tanpa rencana pribadi. |
| Lembaga Pembiayaan | Menilai rencana yang diajukan untuk pembiayaan. | Hanya rencana yang dibagikan kepadanya. |

## Aturan akses utama

| Fitur | Admin | Pengusaha | Pendamping | Analis | Pembiayaan |
| --- | --- | --- | --- | --- | --- |
| Login, logout, ganti password | Ya | Ya | Ya | Ya | Ya |
| Wizard dan Peta Peluang | Ya | Ya | Ya | Ya | Tidak |
| Produk dan Harga, Kalkulator BEP | Ya | Ya | Ya | Lihat | Tidak |
| Menyimpan rencana usaha | Tidak | Ya | Tidak | Tidak | Tidak |
| Membaca rencana usaha | Tidak | Milik sendiri | Dibagikan | Tidak | Dibagikan |
| Memberi catatan | Tidak | Tidak | Ya | Tidak | Tidak |
| Memberi status kelayakan | Tidak | Tidak | Tidak | Tidak | Ya |
| Pemantauan wilayah dan ekspor agregat | Ya | Tidak | Tidak | Ya | Tidak |
| Mengelola akun, data Gold, biaya, audit log | Ya | Tidak | Tidak | Tidak | Tidak |

## Aturan keamanan

- Password disimpan sebagai hash argon2id, bukan teks asli.
- Sistem mengunci akun selama 15 menit setelah lima kali login gagal berturut-turut.
- Sesi pengguna berakhir setelah 30 menit tidak aktif.
- Rencana usaha disaring pada kueri database berdasarkan pemilik atau penerima yang diberi akses.
- Aktivitas penting dicatat pada audit log: login, login gagal, berbagi rencana, perubahan status, ekspor, dan pengelolaan akun.
