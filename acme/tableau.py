"""Vérifications des flux et tableau de bord local.

    python -m acme.tableau --demo      # maquette, sans infrastructure
    python -m acme.tableau             # flux décrits dans infra.json
    python -m acme.tableau --une-fois  # dans le terminal ; code 1 s'il y a un écart
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import rapports
from .demo import PANNES, Maquette
from .infra import InfraInvalide, charger
from .serveur import Erreur, Tableau
from .verif import Verificateur

RACINE = Path(__file__).resolve().parent.parent


def construire(infra: dict, *, maquette: Maquette | None = None, dossier: Path = RACINE / "resultats") -> tuple[Tableau, Verificateur]:
    v = Verificateur(infra, maquette.essai) if maquette else Verificateur(infra)

    def etat(_: dict | None = None) -> dict:
        return {
            "demo": bool(maquette), "domaine": infra["domaine"], "date": v.date, "suivi": v.suivi,
            "sites": infra["sites"], "machines": v.machines(), "liaison": v.liaison(), "flux": v.resultats, "passages": list(v.passages),
            "rapports": maquette.rapports() if maquette else rapports.lire(dossier),
            "pannes": [{"id": k, "nom": n, "active": k in maquette.pannes} for k, n in PANNES.items()] if maquette else [],
        }

    def verifier(_: dict) -> dict:
        v.passer()
        return etat()

    def suivre(a: dict) -> dict:
        v.suivre(a.get("actif") is True)
        return etat()

    def panne(a: dict) -> dict:
        if not maquette or a.get("id") not in PANNES:
            raise Erreur("Réservé à la démonstration.")
        maquette.basculer(a["id"])
        v.passer()
        return etat()

    return Tableau(RACINE / "web", lire={"/api/etat": etat}, agir={"/api/verifier": verifier, "/api/suivre": suivre, "/api/panne": panne}), v


def imprimer(v: Verificateur) -> int:
    resultats = v.passer()
    largeur = max(len(r["machine"]) for r in resultats)
    for r in resultats:
        ms = f"{r['ms']:.0f} ms" if r["ms"] is not None else ""
        print(f"{'OK   ' if r['ok'] else 'ÉCART'}  {r['machine']:<{largeur}}  {r['port']:>5}  {r['service']:<24} attendu {r['attendu'].replace('ferme', 'fermé')}, obtenu {r['obtenu']} {ms}".rstrip())
    ecarts = sum(not r["ok"] for r in resultats)
    print(f"\n{len(resultats) - ecarts} tests conformes sur {len(resultats)}")
    return 1 if ecarts else 0


def main() -> int:
    p = argparse.ArgumentParser(description="Vérifie les flux de l'infrastructure et affiche un tableau de bord local.")
    p.add_argument("--demo", action="store_true", help="maquette, sans infrastructure")
    p.add_argument("--une-fois", action="store_true", help="affiche les résultats dans le terminal et s'arrête")
    p.add_argument("--infra", type=Path, help="autre fichier que infra.json")
    p.add_argument("--port", type=int, default=8780)
    p.add_argument("--sans-navigateur", action="store_true")
    a = p.parse_args()
    try:
        infra = charger(a.infra or RACINE / ("infra.example.json" if a.demo else "infra.json"))
    except InfraInvalide as e:
        print(e, file=sys.stderr)
        return 2
    maquette = Maquette(infra) if a.demo else None
    tableau, v = construire(infra, maquette=maquette)
    if a.une_fois:
        return imprimer(v)
    if maquette:
        v.passer()
    tableau.servir("127.0.0.1", a.port, navigateur=not a.sans_navigateur)
    return 0


if __name__ == "__main__":
    sys.exit(main())
