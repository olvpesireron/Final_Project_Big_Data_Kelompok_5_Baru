import json
import pandas as pd
import h3
from shapely.geometry import shape
from pyspark.sql import functions as F
from pyspark.sql.functions import pandas_udf

@pandas_udf("struct<lat:double,lon:double>")
def titik_tengah(geom_json: pd.Series) -> pd.DataFrame:
    lat, lon = [], []
    for g in geom_json:
        try:
            c = shape(json.loads(g)).centroid     # Point -> dirinya sendiri
            lat.append(c.y); lon.append(c.x)
        except Exception:
            lat.append(None); lon.append(None)
    return pd.DataFrame({"lat": lat, "lon": lon})

@pandas_udf("string")
def ke_h3_8(lat: pd.Series, lon: pd.Series) -> pd.Series:
    return pd.Series([
        h3.latlng_to_cell(a, b, 8) if pd.notna(a) and pd.notna(b) else None
        for a, b in zip(lat, lon)
    ])

def baca_geojsonseq(spark, path):
    """Kembalikan osm_id, tipe, dan geometri (string JSON) tanpa inferensi skema."""
    t = spark.read.text(path)
    return t.select(
        F.get_json_object("value", "$.id").alias("osm_id"),
        F.get_json_object("value", "$.geometry.type").alias("tipe"),
        F.get_json_object("value", "$.geometry").alias("geom"),
        F.get_json_object("value", "$.properties").alias("tag_json"),
    )
