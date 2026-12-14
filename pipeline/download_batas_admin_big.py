
import requests
import json
from pathlib import Path

URL = (
    "https://geoservices.big.go.id/rbi/rest/services/"
    "BATASWILAYAH/BATAS_DESAKEL_AR/MapServer/0/query"
)

PARAMS = {
    "where": "WADMKK = 'Kota Bandung'",
    "outFields": "*",
    "returnGeometry": "true",
    "outSR": "4326",
    "f": "geojson"
}

OUTPUT = Path("data/raw/batas_admin_desa_kelurahan_big.geojson")

print("Mengunduh batas administrasi BIG Kota Bandung...")

response = requests.get(URL, params=PARAMS, timeout=180)
response.raise_for_status()

data = response.json()

if "features" not in data:
    raise ValueError(f"Respons bukan GeoJSON FeatureCollection: {data}")

if not data["features"]:
    raise ValueError(
        "Tidak ada fitur ditemukan. Periksa nama Kota Bandung pada atribut WADMKK."
    )

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
OUTPUT.write_text(
    json.dumps(data, ensure_ascii=False),
    encoding="utf-8"
)

features = data["features"]

kecamatan = set()
kelurahan = set()

for feature in features:
    props = feature.get("properties", {})
    if props.get("WADMKC"):
        kecamatan.add(props["WADMKC"])
    if props.get("WADMKD"):
        kelurahan.add(props["WADMKD"])

print("\n===== HASIL UNDUHAN =====")
print("File:", OUTPUT)
print("Jumlah poligon:", len(features))
print("Jumlah kecamatan:", len(kecamatan))
print("Jumlah kelurahan:", len(kelurahan))
print("Contoh kecamatan:", sorted(kecamatan)[:10])
print("Contoh kelurahan:", sorted(kelurahan)[:10])
print("Atribut contoh:", list(features[0]["properties"].keys()))
print("\nSelesai.")
