"""Démarre le vrai lanceur du système (lancer.sh ou lancer.bat) en mode
démonstration, ouvre la page, puis arrête tout. Utilisé par GitHub Actions.
"""
from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"
OPTIONS = ["--demo", "--sans-navigateur"]


def main() -> int:
    commande = ["cmd", "/c", "lancer.bat", *OPTIONS] if WINDOWS else ["sh", "./lancer.sh", *OPTIONS]
    with tempfile.TemporaryFile() as sortie:
        groupe = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS
                  else {"start_new_session": True})
        processus = subprocess.Popen(
            commande, cwd=RACINE, stdout=sortie, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, env={**os.environ, "CI": "1"}, **groupe,
        )

        def lu() -> str:
            sortie.seek(0)
            return sortie.read().decode("utf-8", "replace")

        try:
            fin = time.time() + 180
            adresse = None
            while time.time() < fin and processus.poll() is None:
                trouve = re.search(r"http://127\.0\.0\.1:\d+/", lu())
                if trouve:
                    adresse = trouve.group()
                    break
                time.sleep(0.5)
            if not adresse:
                print(lu())
                print("ÉCHEC : le tableau de bord n'a pas démarré.")
                return 1
            for chemin in ("", "api/etat"):
                with urllib.request.urlopen(adresse + chemin, timeout=15) as reponse:
                    corps = reponse.read()
                    print(f"{reponse.status} {adresse}{chemin} ({len(corps)} octets)")
            print("Lanceur OK")
            return 0
        finally:
            if WINDOWS:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(processus.pid)], capture_output=True)
            else:
                try:
                    os.killpg(processus.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            processus.wait(20)
            time.sleep(0.5)  # Windows libère le fichier de sortie avec un léger retard


if __name__ == "__main__":
    sys.exit(main())
