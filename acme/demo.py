"""Maquette pour la démonstration : les services sont de petits ports ouverts sur
cette machine, un par flux. Les tests sont donc de vraies connexions TCP."""
from __future__ import annotations

import socket
import threading
import time

from .verif import joindre

PANNES = {
    "vpn": "Couper le VPN",
    "dfs-r2": "Arrêter DFS-R2",
    "regle": "Ouvrir SMB vers CLIENT1",
}


class Maquette:
    def __init__(self, infra: dict):
        self.infra = infra
        self.sites = {m["id"]: m["site"] for m in infra["machines"]}
        self.ids = {m["adresse"]: m["id"] for m in infra["machines"]}
        self.ports: dict[tuple[str, int], int] = {}
        self.pannes: set[str] = set()
        self._ecoutes = []
        for f in infra["flux"]:
            ecoute = socket.create_server(("127.0.0.1", 0))
            self._ecoutes.append(ecoute)
            self.ports[f["cible"], int(f["port"])] = ecoute.getsockname()[1]
            threading.Thread(target=self._accueillir, args=(ecoute,), daemon=True).start()
        self.fermes = {(f["cible"], int(f["port"])) for f in infra["flux"] if f["attendu"] == "ferme"}

    @staticmethod
    def _accueillir(ecoute: socket.socket) -> None:
        while True:
            try:
                ecoute.accept()[0].close()
            except OSError:
                return

    def essai(self, adresse: str, port: int) -> tuple[str, float | None]:
        cible = self.ids[adresse]
        loin = self.sites[cible] == self.infra["liaison"]["vers"]
        if (loin and "vpn" in self.pannes) or cible in self.pannes:
            return "sans réponse", None
        if (cible, port) in self.fermes and not (cible == "client1" and port == 445 and "regle" in self.pannes):
            return "refusé", None
        obtenu, ms = joindre("127.0.0.1", self.ports[cible, port])
        return obtenu, ms + 12 if loin and ms is not None else ms  # détour simulé par le tunnel

    def basculer(self, panne: str) -> None:
        self.pannes ^= {panne}

    def fermer(self) -> None:
        for e in self._ecoutes:
            e.close()

    # --- Rapports PowerShell imaginaires --------------------------------------

    def rapports(self) -> list[dict]:
        i, t = self.infra, time.time()
        f, a = i["fichiers"], i["annuaire"]
        coupe = "vpn" in self.pannes or "dfs-r2" in self.pannes

        def rapport(titre: str, machine: str, age: float, tests: list[tuple]) -> dict:
            tests = [dict(zip(("nom", "attendu", "obtenu", "ok"), x)) for x in tests]
            return {"fichier": "", "titre": titre, "machine": machine, "date": t - age, "ok": sum(x["ok"] for x in tests), "total": len(tests), "tests": tests}

        return [
            rapport("Annuaire", "AD1", 240, [
                ("Services de l'annuaire", "démarrés", "démarrés", True),
                ("Contrôleurs de domaine", str(a["controleurs"]), str(a["controleurs"]), True),
                ("Échecs de réplication", "0", "1" if "vpn" in self.pannes else "0", "vpn" not in self.pannes),
                ("Étendues DHCP", str(a["etendues_dhcp"]), str(a["etendues_dhcp"]), True),
                ("Signature SMB obligatoire", "True", "True", True)]),
            rapport("Dossiers partagés", "DFS-R1", 180, [
                ("Racine de l'espace de noms", "Online", "Online", True),
                ("Serveurs de la racine", str(f["racines"]), "1", False),
                ("Fichiers en attente vers DFS-R2", "0", "14" if coupe else "0", not coupe)]),
            rapport("Accès du profil Production", "CLIENT1", 95, [(d, v, v, True) for d, v in i["droits"]["Production"].items()]),
        ]
