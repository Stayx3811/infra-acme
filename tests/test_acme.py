"""Plan, vérifications, maquette, rapports et protections du serveur local."""
from __future__ import annotations

import copy
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from acme import rapports  # noqa: E402
from acme.demo import Maquette  # noqa: E402
from acme.infra import InfraInvalide, charger, controler  # noqa: E402
from acme.tableau import construire  # noqa: E402
from acme.verif import Verificateur, joindre  # noqa: E402

EXEMPLE = charger(RACINE / "infra.example.json")


class Plan(unittest.TestCase):
    def test_erreurs_expliquees(self):
        def casser(f):
            d = copy.deepcopy(EXEMPLE)
            f(d)
            with self.assertRaises(InfraInvalide) as e:
                controler(d)
            return str(e.exception)

        self.assertIn("inconnue : zz", casser(lambda d: d["flux"][0].update(cible="zz")))
        self.assertIn("hors limites", casser(lambda d: d["flux"][0].update(port=70000)))
        self.assertIn("ouvert ou ferme", casser(lambda d: d["flux"][0].update(attendu="oui")))
        self.assertIn("en double", casser(lambda d: d["machines"].append(d["machines"][0])))
        self.assertIn("999", casser(lambda d: d["machines"][0].update(adresse="10.1.1.999")))
        self.assertIn("il manque", casser(lambda d: d.pop("liaison")))
        with self.assertRaises(InfraInvalide):
            charger(RACINE / "absent.json")

    def test_grille_des_droits(self):
        dossiers = {"Commun", "Direction", "Production", "Ventes"}
        for profil, droits in EXEMPLE["droits"].items():
            self.assertEqual(set(droits), dossiers)
            self.assertLessEqual(set(droits.values()), {"écriture", "lecture", "aucun accès"})
            self.assertEqual(droits[profil], "écriture")


class Connexion(unittest.TestCase):
    def test_port_reel(self):
        with socket.create_server(("127.0.0.1", 0)) as s:
            port = s.getsockname()[1]
            etat, ms = joindre("127.0.0.1", port)
            self.assertEqual(etat, "ouvert")
            self.assertGreaterEqual(ms, 0)
        self.assertIn(joindre("127.0.0.1", port)[0], ("refusé", "sans réponse"))


class Pannes(unittest.TestCase):
    def setUp(self):
        self.m = Maquette(EXEMPLE)
        self.addCleanup(self.m.fermer)
        self.v = Verificateur(EXEMPLE, self.m.essai)

    def etats(self) -> dict[str, str]:
        self.v.passer()
        return {m["id"]: m["etat"] for m in self.v.machines()}

    def test_sain(self):
        etats = self.etats()
        self.assertEqual({e for i, e in etats.items() if i != "bastion"}, {"bon"})
        self.assertEqual(self.v.liaison()["etat"], "bon")

    def test_vpn_coupe(self):
        self.m.basculer("vpn")
        etats = self.etats()
        self.assertEqual((etats["ad1"], etats["ad2"], etats["dfs-r2"], etats["client2"]), ("bon", "grave", "grave", "neutre"))
        self.assertEqual(self.v.liaison()["etat"], "grave")
        self.m.basculer("vpn")
        self.assertEqual(self.etats()["ad2"], "bon")

    def test_une_machine_arretee(self):
        self.m.basculer("dfs-r2")
        self.assertEqual(self.etats()["dfs-r2"], "grave")
        self.assertEqual(self.v.liaison()["etat"], "bon")

    def test_port_ouvert_a_tort(self):
        self.m.basculer("regle")
        self.assertEqual(self.etats()["client1"], "alerte")
        ecarts = [r for r in self.v.resultats if not r["ok"]]
        self.assertEqual([(r["machine"], r["port"], r["obtenu"]) for r in ecarts], [("CLIENT1", 445, "ouvert")])

    def test_suivi(self):
        self.v.intervalle = 0.01
        self.v.suivre(True)
        fin = threading.Event()
        for _ in range(100):
            if len(self.v.passages) >= 2:
                break
            fin.wait(0.05)
        self.v.suivre(False)
        self.assertGreaterEqual(len(self.v.passages), 2)


class Rapports(unittest.TestCase):
    def test_lecture(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "a.json").write_text('\ufeff{"titre":"Annuaire","machine":"AD1","date":1.0,"resultats":[{"nom":"x","attendu":"1","obtenu":"2","ok":false}]}', encoding="utf-8")
            (d / "b.json").write_text("{", encoding="utf-8")
            a, b = rapports.lire(d)
            self.assertEqual((a["ok"], a["total"], a["titre"]), (0, 1, "Annuaire"))
            self.assertIn("Illisible", b["erreur"])
        self.assertEqual(rapports.lire(Path(t)), [])

    @unittest.skipUnless(os.getenv("ACME_RAPPORTS"), "rapports PowerShell absents")
    def test_rapports_powershell(self):
        lus = rapports.lire(RACINE / os.environ["ACME_RAPPORTS"])
        self.assertGreaterEqual(len(lus), 5)
        self.assertFalse([r for r in lus if r.get("erreur")])
        self.assertIn("Accès du profil Production", {r["titre"] for r in lus})


class Serveur(unittest.TestCase):
    def setUp(self):
        self.m = Maquette(EXEMPLE)
        self.tableau, self.v = construire(EXEMPLE, maquette=self.m)
        self.s = self.tableau.ouvrir("127.0.0.1", 0)
        threading.Thread(target=self.s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        for f in (self.m.fermer, self.s.server_close, self.s.shutdown):
            self.addCleanup(f)

    def demander(self, methode: str, chemin: str, corps=None, **entetes) -> tuple[int, dict]:
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_address[1], timeout=15)
        c.request(methode, chemin, json.dumps(corps) if corps is not None else None, entetes)
        r = c.getresponse()
        texte = r.read()
        c.close()
        return r.status, json.loads(texte) if "json" in r.getheader("Content-Type", "") else {}

    def test_page_et_actions(self):
        self.assertEqual(self.demander("GET", "/")[0], 200)
        jeton = {"X-Tableau": self.tableau.jeton}
        code, d = self.demander("POST", "/api/verifier", {}, **jeton)
        self.assertEqual((code, len(d["flux"]), all(f["ok"] for f in d["flux"])), (200, len(EXEMPLE["flux"]), True))
        code, d = self.demander("POST", "/api/panne", {"id": "vpn"}, **jeton)
        self.assertEqual((code, d["liaison"]["etat"]), (200, "grave"))
        self.assertEqual(self.demander("POST", "/api/panne", {"id": "autre"}, **jeton)[0], 400)

    def test_protections(self):
        self.assertEqual(self.demander("POST", "/api/verifier", {})[0], 403)
        self.assertEqual(self.demander("GET", "/api/etat", Host="exemple.test")[0], 421)
        self.assertEqual(self.demander("GET", "/../infra.example.json")[0], 404)


class Terminal(unittest.TestCase):
    def test_codes_de_sortie(self):
        def lancer(*options: str) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, "-m", "acme.tableau", *options], cwd=RACINE, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}, timeout=60)

        r = lancer("--demo", "--une-fois")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"{len(EXEMPLE['flux'])} tests conformes", r.stdout)
        self.assertEqual(lancer("--une-fois", "--infra", "absent.json").returncode, 2)


if __name__ == "__main__":
    unittest.main()
