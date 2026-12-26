"""Teste les flux : chaque port est-il ouvert, ou fermé, comme prévu ?"""
from __future__ import annotations

import socket
import statistics
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

DELAI = 2.0


def joindre(adresse: str, port: int, delai: float = DELAI) -> tuple[str, float | None]:
    """Ouvre puis referme une connexion TCP. Aucune donnée n'est envoyée."""
    debut = time.perf_counter()
    try:
        with socket.create_connection((adresse, port), timeout=delai):
            return "ouvert", (time.perf_counter() - debut) * 1000
    except TimeoutError:
        return "sans réponse", None
    except ConnectionRefusedError:
        return "refusé", None
    except OSError:
        return "injoignable", None


class Verificateur:
    def __init__(self, infra: dict, essai: Callable[[str, int], tuple[str, float | None]] = joindre):
        self.infra = infra
        self.essai = essai
        self.resultats: list[dict] = []
        self.date: float | None = None
        self.passages: deque[dict] = deque(maxlen=60)
        self._verrou = threading.Lock()
        self._suivi = threading.Event()
        self.intervalle = 60.0

    # --- Un passage ---------------------------------------------------------

    def passer(self) -> list[dict]:
        with self._verrou:  # deux clics de suite ne lancent pas deux passages
            machines = {m["id"]: m for m in self.infra["machines"]}

            def tester(f: dict) -> dict:
                m = machines[f["cible"]]
                obtenu, ms = self.essai(m["adresse"], int(f["port"]))
                return {
                    "machine": m["nom"], "cible": m["id"], "site": m["site"], "port": int(f["port"]), "service": f["service"],
                    "attendu": f["attendu"], "obtenu": obtenu, "ms": None if ms is None else round(ms, 1),
                    "ok": (obtenu == "ouvert") == (f["attendu"] == "ouvert"),
                }

            with ThreadPoolExecutor(max_workers=16) as groupe:
                resultats = list(groupe.map(tester, self.infra["flux"]))
            maintenant = time.time()
            self.passages.append({"date": maintenant, "ok": sum(r["ok"] for r in resultats), "total": len(resultats)})
            self.resultats, self.date = resultats, maintenant
            return resultats

    # --- Synthèse -----------------------------------------------------------

    def machines(self) -> list[dict]:
        """État déduit des flux : bon, alerte (un écart), grave (rien ne répond), neutre (rien à tester)."""
        sortie, liaison = [], self.liaison()
        coupe = liaison["vers"] if liaison["etat"] == "grave" else None
        for m in self.infra["machines"]:
            siens = [r for r in self.resultats if r["cible"] == m["id"]]
            voulus = [r for r in siens if r["attendu"] == "ouvert"]
            if m["id"] == self.infra["poste"]:
                etat, mot = "neutre", "Lance les tests"
            elif not siens:
                etat, mot = "neutre", "Non testée"
            elif m["site"] == coupe and not voulus:
                etat, mot = "neutre", "Non vérifiable"  # un port muet ne prouve rien si le site est coupé
            elif all(r["ok"] for r in siens):
                etat, mot = "bon", "Conforme"
            elif voulus and not any(r["ok"] for r in voulus):
                etat, mot = "grave", "Ne répond pas"
            else:
                n = sum(not r["ok"] for r in siens)
                etat, mot = "alerte", f"{n} écart{'s' if n > 1 else ''}"
            sortie.append({**m, "etat": etat, "mot": mot})
        return sortie

    def liaison(self) -> dict:
        """Le tunnel n'est pas interrogé : on regarde si le site « vers » répond à travers lui."""
        voulus = [r for r in self.resultats if r["site"] == self.infra["liaison"]["vers"] and r["attendu"] == "ouvert"]
        ouverts = [r for r in voulus if r["ok"]]
        delais = [r["ms"] for r in ouverts if r["ms"] is not None]
        if not voulus:
            etat, mot = "neutre", "Non testée"
        elif not ouverts:
            etat, mot = "grave", "Hors service"
        else:
            etat, mot = "bon", "En service"
        return {**self.infra["liaison"], "etat": etat, "mot": mot, "ms": round(statistics.median(delais), 1) if delais else None}

    # --- Suivi automatique --------------------------------------------------

    @property
    def suivi(self) -> bool:
        return self._suivi.is_set()

    def suivre(self, actif: bool) -> None:
        if not actif:
            self._suivi.clear()
        elif not self._suivi.is_set():
            self._suivi.set()
            threading.Thread(target=self._boucle, daemon=True).start()

    def _boucle(self) -> None:
        while self._suivi.is_set():
            self.passer()
            fin = time.time() + self.intervalle
            while self._suivi.is_set() and time.time() < fin:
                time.sleep(0.2)
