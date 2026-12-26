#!/usr/bin/env python3
"""Lanceur unique pour Linux, macOS et Windows.

Il prépare infra.json au premier lancement, puis démarre le tableau de bord.
Python suffit : il n'y a aucune dépendance à installer.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
MINIMUM = (3, 11)


def main() -> int:
    if sys.version_info < MINIMUM:
        version = ".".join(map(str, sys.version_info[:2]))
        sys.exit(
            f"Python {MINIMUM[0]}.{MINIMUM[1]} ou plus récent est nécessaire (ici : {version}).\n"
            "  Windows : winget install Python.Python.3.13\n"
            "  macOS   : brew install python\n"
            "  Linux   : sudo apt install python3"
        )
    if "--demo" not in sys.argv and not (RACINE / "infra.json").exists():
        shutil.copyfile(RACINE / "infra.example.json", RACINE / "infra.json")
        print("infra.json créé à partir de infra.example.json : mettez-y vos adresses.")
    # UTF-8 partout : la console Windows afficherait sinon mal les accents.
    environnement = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    try:
        return subprocess.call([sys.executable, "-m", "acme.tableau", *sys.argv[1:]], cwd=RACINE, env=environnement)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
