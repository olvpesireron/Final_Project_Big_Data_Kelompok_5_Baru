# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve()

datas = [
    (str(ROOT / "app"), "app"),
    (str(ROOT / "pipeline" / "gold" / "keuangan.py"), "pipeline/gold"),
    (str(ROOT / "dist" / ("gold_p4_produk.duckdb" if (ROOT / "dist" / "gold_p4_produk.duckdb").is_file() else "gold_p3_keuangan.duckdb")), "dist"),
    (str(ROOT / ".streamlit" / "config.toml"), ".streamlit"),
]

binaries = []

hiddenimports = [
    "auth",
    "data",
    "finance_ui",
    "kalkulator",
    "wizard",
    "produk",
    "rencana",
    "peta",
    "peta_offline",
    "pipeline.gold.keuangan",
    "sqlite3",
]

packages = [
    "streamlit",
    "duckdb",
    "pandas",
    "h3",
    "folium",
    "streamlit_folium",
    "pydeck",
    "argon2",
]

for package in packages:
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [str(ROOT / "packaging" / "run_app.py")],
    pathex=[
        str(ROOT),
        str(ROOT / "app"),
    ],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[str(ROOT / "packaging")],
    excludes=[
        "pyspark",
        "geopandas",
        "shapely",
        "psycopg",
        "pytest",
        "IPython",
        "jupyter",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TitikRintis",
    debug=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="TitikRintis",
)
