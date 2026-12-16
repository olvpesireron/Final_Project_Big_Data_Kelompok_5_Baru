# Panduan Login Admin Lokal (Issue #32)

## Tujuan

Fitur ini menyediakan login **offline** untuk halaman administratif TitikRintis. Data akun ada di SQLite lokal dan password tidak disimpan sebagai teks biasa. Library `argon2-cffi` menghasilkan hash **Argon2id**.

## Menjalankan aplikasi

Dari folder utama proyek, aktifkan lingkungan Python dan jalankan:

```powershell
streamlit run app/main.py
```

Database lokal dibuat otomatis di `data/local/titikrintis_auth.db`. Berkas tersebut tidak diunggah ke GitHub karena merupakan data lokal `.db`.

## Akun demo untuk pengujian lokal

| Field | Nilai |
| --- | --- |
| Username | `admin` |
| Password demo | `TitikRintis!2026` |
| Role | Administrator |

Kredensial itu hanya untuk pengembangan lokal, bukan akun produksi.

## Langkah pengujian manual

1. Jalankan aplikasi dan buka alamat yang diberikan Streamlit.
2. Pada sidebar, isi username `admin` serta password demo di atas.
3. Klik **Masuk**. Sidebar harus menampilkan “Masuk sebagai admin · Administrator”.
4. Buka menu **Pipeline dan Kualitas Data**. Metrik halaman dapat dilihat karena pengguna adalah Administrator.
5. Klik **Logout**, lalu buka menu tersebut kembali. Aplikasi harus menampilkan peringatan halaman khusus Administrator.
6. Untuk menguji lockout, isi password yang salah lima kali. Pesan penguncian 15 menit harus muncul.

## Kontrol yang diterapkan

- Hash password Argon2id, bukan teks biasa.
- SQLite lokal untuk akun dan audit sederhana login.
- Akun dikunci 15 menit setelah lima percobaan gagal.
- Sesi berakhir setelah tidak aktif 30 menit.
- Halaman `Pipeline dan Kualitas Data` dibatasi untuk Administrator.

## Reset akun demo

Tutup aplikasi lalu hapus berkas lokal `data/local/titikrintis_auth.db`. Saat aplikasi dijalankan lagi, akun demo dibuat ulang. Jangan menghapus folder data lain tanpa persetujuan tim.
