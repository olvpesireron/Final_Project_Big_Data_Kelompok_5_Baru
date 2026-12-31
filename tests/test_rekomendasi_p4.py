"""Issue #69: uji perilaku rekomendasi wizard terhadap Gold DuckDB.

Fixture sengaja sintetis: kedua wilayah, biaya, dan skor diperlukan untuk
menguji batas dan tie-break. Tidak ada data lokasi atau biaya aktual yang
diinferensikan dari fixture. Yang diuji adalah fungsi produksi
app.data.rekomendasi(), bukan salinan SQL/fungsi pemeringkatan di tes.
"""
import duckdb
import pytest

from app import data

# ID H3 res8 berbentuk valid, tapi seluruh atribut kandidat di bawah sintetis.
A, B, C, D, E, F, G, H = (
    "888c144c81fffff", "888c144c83fffff", "888c144c85fffff",
    "888c144c87fffff", "888c144c89fffff", "888c144c8dfffff",
    "888c144c93fffff", "888c144c97fffff",
)
KOTA = "Kota Bandung"
KAB = "Kabupaten Bandung"
# h3_8, jenis_usaha, kategori_minat, kabupaten, modal_awal, skor
# Sengaja tidak terurut; ada tie lintas H3 dan dalam H3, kandidat di luar
# filter dengan skor tinggi, dan NULL. Tidak menggunakan snapshot produksi.
ROWS = [
    (E, "Katering", "kuliner", KOTA, 15_000_000, 70),
    (C, "Kedai kopi", "kuliner", KOTA, 18_000_000, 90),
    (A, "Warung makan", "kuliner", KOTA, 12_000_000, 90),
    (F, "Katering", "kuliner", KOTA, 40_000_000, 100),
    (B, "Warung makan", "kuliner", KOTA, 12_000_000, 90),
    (G, "Toko kelontong", "ritel", KOTA, 8_000_000, None),
    (D, "Kedai kopi", "kuliner", KOTA, 10_000_000, 95),
    (A, "Kedai kopi", "kuliner", KOTA, 12_000_000, 90),
    (F, "Toko roti dan kue", "kuliner", KOTA, 19_000_000, 90),
    (B, "Laundry", " JASA ", KOTA, 10_000_000, 99),
    (D, "Pangkas rambut", "jasa", KOTA, 12_000_000, 98),
    (H, "Kedai kopi", "kuliner", KAB, 10_000_000, 100),
    (A, "Toko bangunan", "ritel", KOTA, 9_000_000, None),
    (B, "Toko pakaian", "ritel", KOTA, 11_000_000, 15),
    (C, "Toko pakaian", "ritel", KOTA, 8_000_000, None),
]


@pytest.fixture
def gold_fixture(tmp_path, monkeypatch):
    path = tmp_path / "gold_uji.duckdb"
    with duckdb.connect(str(path)) as conn:
        # Kolom rekomendasi yang diperlukan adapter. Struktur tabel lain
        # tidak ditiru karena tidak diperlukan oleh kueri rekomendasi.
        conn.execute("""
            CREATE TABLE gold_rekomendasi (
                h3_8 VARCHAR, jenis_usaha VARCHAR, kategori_minat VARCHAR,
                kabupaten VARCHAR, modal_awal BIGINT, skor DOUBLE,
                PRIMARY KEY (h3_8, jenis_usaha)
            )
        """)
        conn.executemany(
            "INSERT INTO gold_rekomendasi VALUES (?, ?, ?, ?, ?, ?)", ROWS
        )
    # Ubah hanya lokasi DB; kueri, cache, koneksi read-only, dan
    # pemeringkatan tetap fungsi sesungguhnya dari app/data.py.
    monkeypatch.setattr(data, "DB_PATH", path)
    monkeypatch.setattr(data, "LEGACY_DB_PATH", tmp_path / "tidak_ada.duckdb")
    yield path
    data._cached_query.clear()


def cari(modal, minat="kuliner", wilayah=KOTA):
    return data.rekomendasi(modal, minat, wilayah)


def pasangan(df):
    return list(df[["h3_8", "jenis_usaha"]].itertuples(index=False, name=None))


def test_w4_modal_di_bawah_kebutuhan_tersaring(gold_fixture):
    hasil = cari(11_999_999)
    assert pasangan(hasil) == [(D, "Kedai kopi")]
    assert (hasil["modal_awal"] <= 11_999_999).all()


def test_w4_modal_tepat_sama_diterima(gold_fixture):
    hasil = cari(12_000_000)
    assert pasangan(hasil) == [
        (D, "Kedai kopi"), (A, "Kedai kopi"),
        (A, "Warung makan"), (B, "Warung makan"),
    ]
    assert (hasil["modal_awal"] == 12_000_000).sum() == 3


def test_w4_filter_minat_dan_normalisasi(gold_fixture):
    hasil = cari(20_000_000, " JaSa ")
    assert pasangan(hasil) == [(B, "Laundry"), (D, "Pangkas rambut")]
    assert set(hasil["kategori_minat"].str.strip().str.lower()) == {"jasa"}


def test_w4_filter_wilayah(gold_fixture):
    hasil = cari(20_000_000, "kuliner", KAB)
    assert pasangan(hasil) == [(H, "Kedai kopi")]
    assert set(hasil["kabupaten"]) == {KAB}


def test_w4_skor_sama_urutan_konsisten(gold_fixture):
    # Skor 90 sama lintas empat sel; dua jenis usaha punya H3 yang sama.
    # Lima kandidat memiliki skor 90; hanya empat masuk top-5.
    expected = [
        (D, "Kedai kopi"), (A, "Kedai kopi"), (A, "Warung makan"),
        (B, "Warung makan"), (C, "Kedai kopi"),
    ]
    pertama = cari(20_000_000)
    assert pasangan(pertama) == expected

    # Susun ulang input fisik dan invalidasi cache. Hasil tidak boleh
    # bergantung pada urutan INSERT atau hasil cache sebelumnya.
    with duckdb.connect(str(gold_fixture)) as conn:
        conn.execute("DELETE FROM gold_rekomendasi")
        conn.executemany(
            "INSERT INTO gold_rekomendasi VALUES (?, ?, ?, ?, ?, ?)",
            list(reversed(ROWS)),
        )
    data._cached_query.clear()
    kedua = cari(20_000_000)
    assert pasangan(kedua) == expected
    assert pasangan(cari(20_000_000)) == expected


def test_w4_top_lima_setelah_semua_filter(gold_fixture):
    hasil = cari(20_000_000)
    assert len(hasil) == 5
    assert (hasil["modal_awal"] <= 20_000_000).all()
    assert set(hasil["kategori_minat"]) == {"kuliner"}
    assert set(hasil["kabupaten"]) == {KOTA}
    assert hasil["skor"].tolist() == [95, 90, 90, 90, 90]


def test_w4_skor_null_di_belakang_dan_modal_fallback(gold_fixture):
    hasil = cari(20_000_000, "ritel")
    assert pasangan(hasil) == [
        (B, "Toko pakaian"), (C, "Toko pakaian"),
        (G, "Toko kelontong"), (A, "Toko bangunan"),
    ]
    assert hasil["skor"].iloc[0] == 15
    assert hasil["skor"].iloc[1:].isna().all()


@pytest.mark.parametrize("modal,minat,wilayah", [
    (0, "kuliner", KOTA),
    (20_000_000, "tidak tersedia", KOTA),
    (20_000_000, "kuliner", "Wilayah lain"),
], ids=["modal", "minat", "wilayah"])
def test_w4_hasil_kosong_jika_tidak_ada_kandidat(gold_fixture, modal, minat, wilayah):
    assert cari(modal, minat, wilayah).empty


def test_w4_adapter_gold_read_only(gold_fixture):
    with data.get_connection() as conn:
        assert conn.execute("SELECT current_setting('access_mode')").fetchone()[0] == "read_only"
        assert conn.execute("SELECT COUNT(*) FROM gold_rekomendasi").fetchone()[0] == len(ROWS)
