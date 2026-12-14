# bobot = proporsi relatif; modal = (min, max) rupiah
JENIS_USAHA = {
    "Warung makan":              {"bobot": 20, "modal": (15_000_000, 60_000_000)},
    "Kedai kopi":                {"bobot": 10, "modal": (30_000_000, 120_000_000)},
    "Toko kelontong":            {"bobot": 18, "modal": (20_000_000, 100_000_000)},
    "Laundry":                   {"bobot": 8,  "modal": (25_000_000, 90_000_000)},
    "Bengkel motor":             {"bobot": 6,  "modal": (30_000_000, 100_000_000)},
    "Konter pulsa dan aksesori": {"bobot": 8,  "modal": (10_000_000, 50_000_000)},
    "Fotokopi dan percetakan":   {"bobot": 4,  "modal": (20_000_000, 80_000_000)},
    "Pangkas rambut":            {"bobot": 5,  "modal": (10_000_000, 40_000_000)},
    "Toko roti dan kue":         {"bobot": 5,  "modal": (25_000_000, 100_000_000)},
    "Katering":                  {"bobot": 5,  "modal": (15_000_000, 70_000_000)},
    "Toko bangunan":             {"bobot": 3,  "modal": (80_000_000, 300_000_000)},
    "Toko pakaian":              {"bobot": 8,  "modal": (20_000_000, 100_000_000)},
}
N_UMKM = {"lite": 5_000, "full": 60_000}   # full harus >= 50.000
TGL_BUKA_MIN, TGL_BUKA_MAX = "2015-01-01", "2026-06-30"
