#!/usr/bin/env python3
"""Orkestrator pipeline data platform TitikRintis."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
METADATA = DATA / "metadata" / "durasi.json"
CONTAINER_ROOT = "/home/isnaini/Final_Project_Big_Data_Kelompok_5_Baru"
SPARK_MASTER = "spark://spark-master:7077"


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def has_content(path: Path) -> bool:
    if path.is_file():
        return path.stat().st_size > 0
    if path.is_dir():
        return any(
            item.is_file() and item.stat().st_size > 0
            for item in path.rglob("*")
        )
    return False


def output_status(outputs: list[Path]) -> str:
    present = [path.exists() for path in outputs]

    if not any(present):
        return "READY"

    if all(present) and all(has_content(path) for path in outputs):
        return "SKIP"

    return "BLOCKED"


def python_step(name: str, script: str, outputs: list[str],
                inputs: list[str] | None = None,
                args: list[str] | None = None,
                full_only: bool = False) -> dict:
    return {
        "name": name,
        "script": script,
        "outputs": [DATA / item for item in outputs],
        "inputs": [DATA / item for item in (inputs or [])],
        "args": args or [],
        "full_only": full_only,
    }


def build_steps(profile: str) -> list[dict]:
    if profile == "lite":
        return [
            {
                "name": "Ingest OSM Lite",
                "shell": "pipeline/osm_ingest.sh",
                "outputs": [
                    DATA / "raw/lite.osm.pbf",
                    *[
                        DATA / f"landing/osm/{name}.geojsonseq"
                        for name in ("usaha", "bangunan", "jalan", "batas")
                    ],
                ],
                "inputs": [],
            },
            python_step(
                "Generate data sintetis UMKM",
                "pipeline/sintetis.py",
                ["bronze/umkm_mitra", "label/kotor.parquet"],
            ),
            python_step(
                "Bronze OSM Lite",
                "pipeline/bronze_osm.py",
                [f"bronze/osm_{name}" for name in
                 ("usaha", "bangunan", "jalan", "batas")],
                ["landing/osm/usaha.geojsonseq",
                 "landing/osm/bangunan.geojsonseq",
                 "landing/osm/jalan.geojsonseq",
                 "landing/osm/batas.geojsonseq"],
            ),
            python_step(
                "Silver OSM Usaha Lite",
                "pipeline/build_silver_osm_usaha.py",
                ["silver/silver_osm_usaha"],
                ["bronze/osm_usaha"],
            ),
            python_step(
                "H3 Usaha Lite",
                "pipeline/build_h3_usaha.py",
                ["silver/silver_osm_usaha_h3"],
                ["silver/silver_osm_usaha"],
            ),
            python_step(
                "Agregasi H3 Lite",
                "pipeline/build_agregat_h3_usaha.py",
                [
                    "silver/silver_h3_usaha_agregat",
                    "silver/silver_indeks_h3_usaha",
                ],
                ["silver/silver_osm_usaha_h3"],
            ),
        ]

    return [
        {
            "name": "Ingest OSM Full",
            "shell": "pipeline/osm_ingest_full.sh",
            "outputs": [
                DATA / f"landing/full/{name}.geojsonseq"
                for name in ("usaha", "bangunan", "jalan", "batas")
            ],
            "inputs": [
                DATA / "raw/full/full_3_provinsi_multipolygon.osm.pbf"
            ],
        },
        *[
            python_step(
                f"Bronze OSM Full - {name}",
                "pipeline/bronze_osm_full.py",
                [f"bronze/full/osm_{name}_cluster_w4"
                 if name != "batas"
                 else "bronze/full/osm_batas_cluster_w4_final"],
                [f"landing/full/{name}.geojsonseq"],
                ["--dataset", name, "--output",
                 f"osm_{name}_cluster_w4"
                 if name != "batas"
                 else "osm_batas_cluster_w4_final"],
                full_only=True,
            )
            for name in ("usaha", "bangunan", "jalan", "batas")
        ],
        python_step(
            "Audit Hierarki Administrasi Full",
            "pipeline/audit_hierarki_admin_full.py",
            [
                "audit/full/hierarki_administrasi/hierarki_admin_full.csv",
                "audit/full/hierarki_administrasi/hierarki_admin_perlu_review.csv",
                "audit/full/hierarki_administrasi/hierarki_admin_full_parquet",
            ],
            ["bronze/full/osm_batas_cluster_w4_final"],
            full_only=True,
        ),
        python_step(
            "Silver Full",
            "pipeline/build_silver_full.py",
            [
                "silver/full/silver_usaha_full",
                "silver/full/silver_bangunan_full",
                "silver/full/silver_jalan_full",
                "silver/full/silver_batas_full",
                "silver/full/silver_hierarki_admin_full",
            ],
            [
                "bronze/full/osm_usaha_cluster_w4",
                "bronze/full/osm_bangunan_cluster_w4",
                "bronze/full/osm_jalan_cluster_w4",
                "bronze/full/osm_batas_cluster_w4_final",
                "audit/full/hierarki_administrasi/hierarki_admin_full_parquet",
            ],
            ["--mode", "local"],
            full_only=True,
        ),
        python_step(
            "H3 Usaha Full",
            "pipeline/build_h3_usaha_full.py",
            ["silver/full/silver_usaha_h3_full"],
            ["silver/full/silver_usaha_full"],
            ["--mode", "local"],
            full_only=True,
        ),
        python_step(
            "Agregasi H3 Full",
            "pipeline/build_agregat_h3_usaha_full.py",
            [
                "silver/full/silver_h3_usaha_agregat_full",
                "silver/full/silver_indeks_h3_usaha_full",
            ],
            ["silver/full/silver_usaha_h3_full"],
            ["--mode", "local"],
            full_only=True,
        ),
        python_step(
            "Agregasi H3 Resolusi 6 Full",
            "pipeline/build_agregat_h3_res6_full.py",
            ["silver/full/silver_h3_res6_usaha_agregat_full"],
            ["silver/full/silver_usaha_h3_full"],
            ["--mode", "local"],
            full_only=True,
        ),
        python_step(
            "Agregasi Omzet Full (Batch)",
            "pipeline/build_agregat_omzet_full.py",
            ["silver/hasil_full/silver_streaming_omzet_jam_full"],
            ["bronze/transaksi_pos"],
            full_only=True,
        ),
    ]


def server_command(step: dict) -> list[str]:
    script = f"{CONTAINER_ROOT}/{step['script']}"
    args = list(step.get("args", []))

    if step["script"] == "pipeline/build_silver_full.py":
        args = ["--mode", "cluster"]
    elif step["script"] == "pipeline/build_h3_usaha_full.py":
        args = ["--mode", "cluster"]
    elif step["script"] == "pipeline/build_agregat_h3_usaha_full.py":
        args = ["--mode", "cluster"]
    elif step["script"] == "pipeline/build_agregat_h3_res6_full.py":
        args = ["--mode", "cluster"]

    return [
        "docker", "compose", "exec", "-T",
        "-w", CONTAINER_ROOT,
        "spark-master",
        "/opt/spark/bin/spark-submit",
        "--master", SPARK_MASTER,
        script,
        *args,
    ]


def check_server() -> None:
    result = subprocess.run(
        ["docker", "compose", "ps", "--status", "running", "--services"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError("Tidak dapat memeriksa layanan Docker Compose.")

    running = set(result.stdout.split())
    required = {"spark-master", "spark-worker-1", "spark-worker-2"}
    missing = required - running

    if missing:
        raise RuntimeError(
            "Mode server memerlukan layanan yang sudah berjalan: "
            + ", ".join(sorted(missing))
            + ". Jalankan layanan Docker secara manual terlebih dahulu."
        )


def save_duration(record: dict) -> None:
    METADATA.parent.mkdir(parents=True, exist_ok=True)

    records = []
    if METADATA.exists():
        try:
            records = json.loads(METADATA.read_text(encoding="utf-8"))
            if not isinstance(records, list):
                records = []
        except (json.JSONDecodeError, OSError):
            records = []

    records.append(record)
    temporary = METADATA.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(records, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary.replace(METADATA)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Orkestrator pipeline data platform TitikRintis"
    )
    parser.add_argument(
        "--profile", choices=("lite", "full"), default="lite"
    )
    parser.add_argument(
        "--mode", choices=("analis", "server"), default="analis"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Tampilkan rencana tanpa menjalankan pipeline.",
    )
    args = parser.parse_args()

    if args.profile == "lite" and args.mode == "server":
        parser.error(
            "Mode server untuk Lite belum didukung oleh skrip Lite "
            "yang masih menggunakan konfigurasi Spark lokal."
        )

    if args.mode == "server":
        try:
            check_server()
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    steps = build_steps(args.profile)
    print(f"Profil : {args.profile}")
    print(f"Mode   : {args.mode}")
    print(f"Dry run: {'Ya' if args.dry_run else 'Tidak'}")
    print("=" * 72)

    failed = False

    for index, step in enumerate(steps, start=1):
        if step.get("full_only") and args.profile != "full":
            print(f"\\n[{index}/{len(steps)}] {step['name']}")
            print("STATUS: SKIP - hanya untuk profil Full.")
            continue

        outputs = step["outputs"]
        status = output_status(outputs)

        print(f"\n[{index}/{len(steps)}] {step['name']}")

        if status == "SKIP":
            print("STATUS: SKIP - seluruh output sudah tersedia.")
            continue

        if status == "BLOCKED":
            print("STATUS: BLOCKED - output ada tetapi tidak lengkap/kosong.")
            for path in outputs:
                print(f"  - {rel(path)}: "
                      f"{'ada' if path.exists() else 'belum ada'}")
            failed = True
            break

        missing_inputs = [
            path for path in step.get("inputs", [])
            if not has_content(path)
        ]
        if missing_inputs:
            print("STATUS: BLOCKED - input belum tersedia:")
            for path in missing_inputs:
                print(f"  - {rel(path)}")
            failed = True
            break

        if "shell" in step:
            command = ["bash", step["shell"]]
        elif (
            args.mode == "server"
            and step["script"] != "pipeline/audit_hierarki_admin_full.py"
        ):
            command = server_command(step)
        else:
            command = [
                sys.executable,
                step["script"],
                *step.get("args", []),
            ]
            if step["script"] == "pipeline/build_silver_full.py":
                command += ["--mode", "local"]

        print("STATUS: READY")
        print("COMMAND:", " ".join(command))

        if args.dry_run:
            continue

        started = time.monotonic()
        result = subprocess.run(command, cwd=ROOT)
        elapsed = round(time.monotonic() - started, 2)

        record = {
            "timestamp": datetime.now().astimezone().isoformat(),
            "profile": args.profile,
            "mode": args.mode,
            "step": step["name"],
            "status": "SUCCESS" if result.returncode == 0 else "FAILED",
            "duration_seconds": elapsed,
            "command": command,
        }
        save_duration(record)

        print(f"Durasi: {elapsed} detik")
        if result.returncode != 0:
            print(f"STATUS: FAILED (exit code {result.returncode})")
            failed = True
            break

        if output_status(outputs) != "SKIP":
            print("STATUS: FAILED - output tidak terdeteksi lengkap.")
            failed = True
            break

        print("STATUS: SUCCESS")

    print("\n" + "=" * 72)
    if failed:
        print("PIPELINE BERHENTI. Periksa pesan pada langkah yang gagal.")
        return 1

    print(
        "DRY-RUN SELESAI."
        if args.dry_run
        else "PIPELINE SELESAI / SELURUH OUTPUT SUDAH TERSEDIA."
    )
    print("Catatan: streaming dan pipeline Gold tidak dijalankan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
