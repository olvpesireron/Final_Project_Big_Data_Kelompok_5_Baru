#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INPUT="$BASE_DIR/data/raw/full/full_3_provinsi_multipolygon.osm.pbf"
RAW="$BASE_DIR/data/raw/full/filtered"
OUTPUT="$BASE_DIR/data/landing/full"

if [[ ! -f "$INPUT" ]]; then
    echo "ERROR: File PBF sumber tidak ditemukan: $INPUT" >&2
    exit 1
fi

for cmd in osmium; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "ERROR: Perintah $cmd tidak ditemukan." >&2
        exit 1
    fi
done

mkdir -p "$RAW" "$OUTPUT"

outputs=(
    "$RAW/usaha.osm.pbf"
    "$RAW/bangunan.osm.pbf"
    "$RAW/jalan.osm.pbf"
    "$RAW/batas.osm.pbf"
    "$OUTPUT/usaha.geojsonseq"
    "$OUTPUT/bangunan.geojsonseq"
    "$OUTPUT/jalan.geojsonseq"
    "$OUTPUT/batas.geojsonseq"
)

for file in "${outputs[@]}"; do
    if [[ -e "$file" ]]; then
        echo "ERROR: Output sudah ada, tidak akan ditimpa: $file" >&2
        exit 1
    fi
done

echo "Sumber: $INPUT"
echo "Mulai ekstraksi OSM Full..."

echo "[1/4] Filter usaha"
osmium tags-filter "$INPUT" \
    nwr/shop nwr/amenity nwr/craft \
    -o "$RAW/usaha.osm.pbf"

echo "[2/4] Filter bangunan"
osmium tags-filter "$INPUT" \
    nwr/building \
    -o "$RAW/bangunan.osm.pbf"

echo "[3/4] Filter jalan"
osmium tags-filter "$INPUT" \
    w/highway \
    -o "$RAW/jalan.osm.pbf"

echo "[4/4] Filter batas administratif"
osmium tags-filter "$INPUT" \
    r/boundary=administrative \
    -o "$RAW/batas.osm.pbf"

echo "Ekspor ke GeoJSONSeq..."

for jenis in usaha bangunan jalan batas; do
    osmium export "$RAW/$jenis.osm.pbf" \
        -f geojsonseq \
        -x print_record_separator=false \
        --add-unique-id=type_id \
        -o "$OUTPUT/$jenis.geojsonseq"
done

echo
echo "===== INGEST OSM FULL SELESAI ====="
du -h "$RAW"/*.osm.pbf "$OUTPUT"/*.geojsonseq
