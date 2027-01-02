# Pemetaan tag OSM ke 12 kategori usaha standar.
# Digunakan sebagai acuan bersama untuk pipeline Silver.

OSM_MAPPING = {
    # Warung makan
    "amenity=restaurant": "Warung makan",
    "amenity=fast_food": "Warung makan",

    # Kedai kopi
    "amenity=cafe": "Kedai kopi",

    # Toko kelontong
    "shop=convenience": "Toko kelontong",
    "shop=supermarket": "Toko kelontong",
    "shop=general": "Toko kelontong",
    "shop=kiosk": "Toko kelontong",

    # Laundry
    "shop=laundry": "Laundry",
    "shop=dry_cleaning": "Laundry",

    # Bengkel
    "shop=motorcycle": "Bengkel motor",
    "shop=motorcycle_repair": "Bengkel motor",

    # Konter HP
    "shop=mobile_phone": "Konter pulsa dan aksesori HP",

    # Fotokopi dan percetakan
    "shop=copyshop": "Fotokopi dan percetakan",
    "craft=printer": "Fotokopi dan percetakan",
    "craft=print_shop": "Fotokopi dan percetakan",
    "craft=printing": "Fotokopi dan percetakan",

    # Pangkas rambut
    "shop=hairdresser": "Pangkas rambut",

    # Toko roti dan kue
    "shop=bakery": "Toko roti dan kue",
    "shop=pastry": "Toko roti dan kue",

    # Katering
    "craft=caterer": "Katering",

    # Toko bangunan
    "shop=hardware": "Toko bangunan",
    "shop=building_materials": "Toko bangunan",
    "shop=doityourself": "Toko bangunan",

    # Toko pakaian
    "shop=clothes": "Toko pakaian",
}


def mapping_jenis_usaha(tags):
    """
    Menerima dictionary tag OSM.
    Mengembalikan kategori standar atau 'lainnya'.
    """
    if not isinstance(tags, dict):
        return "lainnya"

    for key, value in tags.items():
        kategori = OSM_MAPPING.get(f"{key}={value}")
        if kategori:
            return kategori

    return "lainnya"
