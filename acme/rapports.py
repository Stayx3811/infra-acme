"""Rapports JSON écrits par les scripts PowerShell dans resultats/."""
from __future__ import annotations

import json
from pathlib import Path

TAILLE_MAX = 512 * 1024


def lire(dossier: Path) -> list[dict]:
    rapports = []
    for f in sorted(dossier.glob("*.json")) if dossier.is_dir() else []:
        try:
            if f.stat().st_size > TAILLE_MAX:
                raise ValueError("fichier trop gros")
            d = json.loads(f.read_text(encoding="utf-8-sig"))
            tests = [{"nom": str(t["nom"]), "attendu": str(t["attendu"]), "obtenu": str(t["obtenu"]), "ok": t["ok"] is True} for t in d["resultats"]]
            rapports.append({"fichier": f.name, "titre": str(d["titre"]), "machine": str(d["machine"]), "date": float(d["date"]),
                             "ok": sum(t["ok"] for t in tests), "total": len(tests), "tests": tests})
        except (OSError, ValueError, KeyError, TypeError) as e:
            rapports.append({"fichier": f.name, "titre": f.name, "machine": "", "date": None, "ok": 0, "total": 0, "tests": [], "erreur": f"Illisible : {e}"})
    return rapports
