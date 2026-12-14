
# Pemetaan tag OSM ke 12 kategori usaha standar

OSM_MAPPING = {
    "amenity=restaurant": "Warung makan",
    "amenity=fast_food": "Warung makan",

    "amenity=cafe": "Kedai kopi",

    "shop=convenience": "Toko kelontong",
    "shop=supermarket": "Toko kelontong",

    "shop=laundry": "Laundry",
    "shop=dry_cleaning": "Laundry",

    "shop=motorcycle": "Bengkel motor",
    "shop=motorcycle_repair": "Bengkel motor",

    "shop=mobile_phone": "Konter pulsa dan aksesori HP",

    "shop=copyshop": "Fotokopi dan percetakan",
    "craft=printer": "Fotokopi dan percetakan",

    "shop=hairdresser": "Pangkas rambut",

    "shop=bakery": "Toko roti dan kue",
    "shop=pastry": "Toko roti dan kue",

    "craft=caterer": "Katering",

    "shop=hardware": "Toko bangunan",
    "shop=doityourself": "Toko bangunan",

    "shop=clothes": "Toko pakaian",
}


def mapping_jenis_usaha(tags):
    """
    tags adalah dictionary tag OSM.
    Mengembalikan kategori standar atau 'lainnya'.
    """

    if not isinstance(tags, dict):
        return "lainnya"

    for key, value in tags.items():
        tag = f"{key}={value}"

        if tag in OSM_MAPPING:
            return OSM_MAPPING[tag]

    return "lainnya"
