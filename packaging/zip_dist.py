"""Membuat paket ZIP release TitikRintis."""

import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "release_build" / "TitikRintis"
OUTPUT = ROOT / "release"

VERSION = "v0.1.0"
ZIP_NAME = f"TitikRintis-{VERSION}-Windows.zip"


def main():
    if not (SOURCE / "TitikRintis.exe").is_file():
        raise FileNotFoundError("Hasil build EXE belum tersedia.")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    zip_path = OUTPUT / ZIP_NAME

    with ZipFile(zip_path, "w", ZIP_DEFLATED) as archive:
        for file in sorted(SOURCE.rglob("*")):
            if not file.is_file():
                continue

            relative = file.relative_to(SOURCE)

            if relative.parts[0] == "data":
                continue

            if file.suffix.lower() in {
                ".db", ".sqlite", ".sqlite3",
                ".db-wal", ".db-shm", ".db-journal"
            }:
                continue

            archive.write(file, Path("TitikRintis") / relative)

    checksum = hashlib.sha256()

    with zip_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            checksum.update(chunk)

    checksum_path = OUTPUT / "SHA256SUMS.txt"
    checksum_path.write_text(
        f"{checksum.hexdigest()}  {ZIP_NAME}\n",
        encoding="utf-8"
    )

    print(f"ZIP berhasil dibuat: {zip_path}")
    print(f"Ukuran: {zip_path.stat().st_size / 1024**2:.2f} MB")
    print(f"Checksum: {checksum_path}")


if __name__ == "__main__":
    main()