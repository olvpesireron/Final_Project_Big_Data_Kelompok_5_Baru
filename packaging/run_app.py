"""Launcher aplikasi portable TitikRintis."""

import os
import sys
import webbrowser
from pathlib import Path
from threading import Timer

from streamlit.web import cli as stcli


def main():
    if getattr(sys, "frozen", False):
        base_dir = Path(sys._MEIPASS)
        app_dir = Path(sys.executable).resolve().parent
    else:
        base_dir = Path(__file__).resolve().parent.parent
        app_dir = base_dir

    os.chdir(base_dir)

    sys.path.insert(0, str(base_dir))
    sys.path.insert(0, str(base_dir / "app"))

    auth_path = app_dir / "data" / "local" / "titikrintis_auth.db"
    auth_path.parent.mkdir(parents=True, exist_ok=True)

    os.environ["TITIKRINTIS_AUTH_DB"] = str(auth_path)

    main_file = base_dir / "app" / "main.py"

    if not main_file.is_file():
        raise FileNotFoundError(f"File tidak ditemukan: {main_file}")

    sys.argv = [
    "streamlit",
    "run",
    str(main_file),
    "--global.developmentMode=false",
    "--server.headless=true",
    "--server.address=127.0.0.1",
    "--server.port=8502",
    "--server.fileWatcherType=none",
    "--browser.gatherUsageStats=false",
]

    Timer(
        3.0,
        lambda: webbrowser.open("http://127.0.0.1:8502")
    ).start()

    sys.exit(stcli.main())


if __name__ == "__main__":
    main()