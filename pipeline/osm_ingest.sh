
#!/bin/bash

set -euo pipefail

# =====================================
# KONFIGURASI DIREKTORI
# =====================================

INPUT="data/raw/lite.osm.pbf"
RAW="data/raw"
OUTPUT="data/landing/osm"

mkdir -p "$RAW" "$OUTPUT"

# =====================================
# 1. FILTER DATA USAHA
# =====================================

osmium tags-filter "$INPUT" \
    nwr/shop \
    nwr/amenity \
    nwr/craft \
    -o "$RAW/usaha.osm.pbf"

# =====================================
# 2. FILTER DATA BANGUNAN
# =====================================

osmium tags-filter "$INPUT" \
    nwr/building \
    -o "$RAW/bangunan.osm.pbf"

# =====================================
# 3. FILTER DATA JALAN
# =====================================

osmium tags-filter "$INPUT" \
    w/highway \
    -o "$RAW/jalan.osm.pbf"

# =====================================
# 4. FILTER BATAS ADMINISTRASI
# =====================================

osmium tags-filter "$INPUT" \
    r/boundary=administrative \
    -o "$RAW/batas.osm.pbf"

# =====================================
# 5. EKSPOR USAHA
# =====================================

osmium export "$RAW/usaha.osm.pbf" \
    -f geojsonseq \
    -x print_record_separator=false \
    --add-unique-id=type_id \
    -o "$OUTPUT/usaha.geojsonseq"

# =====================================
# 6. EKSPOR BANGUNAN
# =====================================

osmium export "$RAW/bangunan.osm.pbf" \
    -f geojsonseq \
    -x print_record_separator=false \
    --add-unique-id=type_id \
    -o "$OUTPUT/bangunan.geojsonseq"

# =====================================
# 7. EKSPOR JALAN
# =====================================

osmium export "$RAW/jalan.osm.pbf" \
    -f geojsonseq \
    -x print_record_separator=false \
    --add-unique-id=type_id \
    -o "$OUTPUT/jalan.geojsonseq"

# =====================================
# 8. EKSPOR BATAS
# =====================================

osmium export "$RAW/batas.osm.pbf" \
    -f geojsonseq \
    -x print_record_separator=false \
    --add-unique-id=type_id \
    -o "$OUTPUT/batas.geojsonseq"

echo "Seluruh proses ekstraksi dan ekspor selesai."
