"""Lecture de infra.json, la description des sites, des machines et des flux.

Le même fichier sert aux scripts PowerShell : une adresse ne se corrige qu'ici.
"""
from __future__ import annotations

import ipaddress
import json
from pathlib import Path

ATTENDUS = ("ouvert", "ferme")


class InfraInvalide(ValueError):
    """infra.json est absent ou mal rempli : le message dit où."""


def charger(chemin: Path) -> dict:
    try:
        infra = json.loads(chemin.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise InfraInvalide(f"{chemin.name} est absent : copiez infra.example.json, ou lancez lancer.py.") from None
    except ValueError as e:
        raise InfraInvalide(f"{chemin.name} est mal écrit : {e}") from None
    return controler(infra)


def controler(infra: dict) -> dict:
    try:
        sites = {s["id"] for s in infra["sites"]}
        machines: dict[str, dict] = {}
        for m in infra["machines"]:
            if m["id"] in machines:
                raise InfraInvalide(f"Machine en double : {m['id']}")
            if m["site"] not in sites:
                raise InfraInvalide(f"{m['id']} : site inconnu « {m['site']} »")
            ipaddress.ip_address(m["adresse"])
            m["nom"], m["role"] = str(m["nom"]), str(m.get("role", ""))
            machines[m["id"]] = m
        for f in infra["flux"]:
            if f["cible"] not in machines:
                raise InfraInvalide(f"Flux vers une machine inconnue : {f['cible']}")
            if not 1 <= int(f["port"]) <= 65535:
                raise InfraInvalide(f"{f['cible']} : port {f['port']} hors limites")
            if f["attendu"] not in ATTENDUS:
                raise InfraInvalide(f"{f['cible']} : « attendu » vaut ouvert ou ferme, pas « {f['attendu']} »")
        for bout in ("de", "vers"):
            if infra["liaison"][bout] not in sites:
                raise InfraInvalide(f"Liaison : site inconnu « {infra['liaison'][bout]} »")
        if infra["poste"] not in machines:
            raise InfraInvalide(f"Poste inconnu : {infra['poste']}")
    except KeyError as e:
        raise InfraInvalide(f"infra.json : il manque {e}") from None
    except (TypeError, ValueError) as e:
        if isinstance(e, InfraInvalide):
            raise
        raise InfraInvalide(f"infra.json : {e}") from None
    return infra
