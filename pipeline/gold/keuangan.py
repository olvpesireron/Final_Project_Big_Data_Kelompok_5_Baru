"""Perhitungan modal, BEP, laba bulanan, dan lama balik modal (R2.2).

Fungsi murni Python (tanpa Spark) supaya bisa dipakai ulang oleh
kalkulator di aplikasi (Developer 3) dan diuji dengan pytest.
"""

FAKTOR_SKENARIO = {"pesimis": 0.7, "realistis": 1.0, "optimis": 1.2}
BELUM_BALIK_MODAL = "belum balik modal"


def bep(biaya_tetap: float, harga: float, biaya_var: float,
        modal: float, q: float) -> dict:
    """Hitung BEP unit, BEP rupiah, laba bulanan, dan lama balik modal.

    biaya_tetap : biaya tetap per bulan (rupiah)
    harga       : harga jual per unit (rupiah)
    biaya_var   : biaya variabel per unit (rupiah)
    modal       : modal awal (rupiah)
    q           : perkiraan penjualan per bulan (unit)

    Bila harga <= biaya_var (margin tidak positif) BEP tidak ada.
    Bila laba bulanan <= 0, balik_modal_bulan = None; aplikasi harus
    menampilkannya sebagai "belum balik modal", bukan angka negatif.
    """
    margin = harga - biaya_var
    if margin <= 0:
        return {"bep_unit": None, "bep_rp": None, "laba": None,
                "balik_modal_bulan": None,
                "catatan": "harga di bawah biaya variabel"}

    laba = margin * q - biaya_tetap
    bep_unit = biaya_tetap / margin
    if laba > 0:
        balik_modal, catatan = modal / laba, ""
    else:
        balik_modal, catatan = None, BELUM_BALIK_MODAL
    return {"bep_unit": bep_unit, "bep_rp": bep_unit * harga, "laba": laba,
            "balik_modal_bulan": balik_modal, "catatan": catatan}


def tiga_skenario(biaya_tetap: float, harga: float, biaya_var: float,
                  modal: float, q: float) -> dict:
    """Jalankan bep() untuk skenario pesimis (Q x 0,7), realistis (Q), optimis (Q x 1,2)."""
    return {nama: bep(biaya_tetap, harga, biaya_var, modal, q * faktor)
            for nama, faktor in FAKTOR_SKENARIO.items()}


def sensitivitas(biaya_tetap: float, harga: float, biaya_var: float,
                 modal: float, q: float, sewa: float, persen: int = 10) -> list:
    """Perubahan lama balik modal (skenario realistis) bila harga, biaya
    variabel, atau sewa berubah -persen% dan +persen%.

    sewa adalah bagian dari biaya_tetap; yang diubah hanya komponen sewa.
    """
    hasil = []
    for variabel in ("harga", "biaya_var", "sewa"):
        for ubah in (-persen, persen):
            f = 1 + ubah / 100
            h, v, bt = harga, biaya_var, biaya_tetap
            if variabel == "harga":
                h = harga * f
            elif variabel == "biaya_var":
                v = biaya_var * f
            else:
                bt = biaya_tetap + sewa * (f - 1)
            r = bep(bt, h, v, modal, q)
            hasil.append({"variabel": variabel, "perubahan_persen": ubah,
                          "balik_modal_realistis": r["balik_modal_bulan"]})
    return hasil
