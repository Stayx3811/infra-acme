"""Petit serveur web local pour le tableau de bord.

Bibliothèque standard uniquement. Il n'écoute que sur 127.0.0.1 par défaut et
applique trois protections, parce qu'une page web ouverte dans un autre onglet
peut elle aussi envoyer des requêtes vers localhost :

  - l'en-tête Host doit désigner cette machine (contre le « DNS rebinding ») ;
  - toute action (POST) doit porter le jeton tiré au sort au démarrage, que
    seule la page du tableau de bord connaît ;
  - la politique de contenu interdit les scripts qui ne viennent pas d'ici.
"""
from __future__ import annotations

import json
import logging
import mimetypes
import secrets
import socket
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

log = logging.getLogger("tableau")

# Windows lit les types MIME dans le registre, où .js vaut parfois text/plain :
# le navigateur refuse alors le script. On les fixe donc nous-mêmes.
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".webp": "image/webp",
    ".png": "image/png",
}
CORPS_MAX = 256 * 1024


class Erreur(Exception):
    """Erreur à montrer telle quelle à l'utilisateur."""

    def __init__(self, message: str, code: int = 400):
        super().__init__(message)
        self.code = code


Route = Callable[[dict], Any]


class Tableau:
    """Routes et fichiers d'un tableau de bord."""

    def __init__(
        self,
        dossier_web: Path,
        *,
        lire: dict[str, Route],
        agir: dict[str, Route] | None = None,
        images: str = "'self' data:",
    ):
        self.dossier_web = dossier_web.resolve()
        self.lire = lire
        self.agir = agir or {}
        self.images = images
        self.jeton = secrets.token_urlsafe(24)
        self.hotes: set[str] = {"localhost", "127.0.0.1", "[::1]"}

    # --- Démarrage ----------------------------------------------------------

    def ouvrir(self, hote: str, port: int) -> ThreadingHTTPServer:
        """Réserve un port : celui demandé, sinon l'un des vingt suivants."""
        if hote not in ("127.0.0.1", "localhost", "0.0.0.0", "::1"):
            self.hotes.add(hote.lower())
        if hote == "0.0.0.0":
            # Écoute sur tout le réseau : c'est un choix explicite, on accepte
            # donc les noms et adresses de cette machine.
            self.hotes.add(socket.gethostname().lower())
            try:
                self.hotes.update(socket.gethostbyname_ex(socket.gethostname())[2])
            except OSError:
                pass

        gestionnaire = _fabrique(self)
        derniere: OSError | None = None
        for essai in range(port, port + 20) if port else [0]:
            try:
                return _Serveur((hote, essai), gestionnaire)
            except OSError as e:
                derniere = e
        raise SystemExit(f"Aucun port libre entre {port} et {port + 19} : {derniere}")

    def servir(self, hote: str, port: int, *, navigateur: bool = True) -> None:
        serveur = self.ouvrir(hote, port)
        visible = "127.0.0.1" if hote == "0.0.0.0" else hote
        adresse = f"http://{visible}:{serveur.server_address[1]}/"
        print(f"\n  Tableau de bord : {adresse}\n  Arrêt : Ctrl+C\n", flush=True)
        if navigateur:
            try:
                webbrowser.open(adresse)
            except webbrowser.Error:
                pass
        try:
            serveur.serve_forever(poll_interval=0.3)
        except KeyboardInterrupt:
            pass
        finally:
            serveur.server_close()


class _Serveur(ThreadingHTTPServer):
    daemon_threads = True
    # Sous Windows, SO_REUSEADDR laisserait deux programmes prendre le même
    # port en silence. On le coupe pour que le port occupé soit bien détecté.
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")


def _fabrique(tableau: Tableau) -> type[BaseHTTPRequestHandler]:
    class Gestionnaire(BaseHTTPRequestHandler):
        server_version = "tableau"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        # --- Sorties --------------------------------------------------------

        def _entetes(self, code: int, type_mime: str, taille: int, cache: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", type_mime)
            self.send_header("Content-Length", str(taille))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; style-src 'self'; "
                f"font-src 'self'; connect-src 'self'; img-src {tableau.images}; "
                "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            )
            self.end_headers()

        def _json(self, donnees: Any, code: int = 200) -> None:
            corps = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
            self._entetes(code, TYPES[".json"], len(corps), "no-store")
            self.wfile.write(corps)

        def _erreur(self, message: str, code: int) -> None:
            self._json({"ok": False, "erreur": message}, code)

        # --- Entrées --------------------------------------------------------

        def _hote_connu(self) -> bool:
            brut = (self.headers.get("Host") or "").lower()
            nom = brut.rsplit(":", 1)[0] if not brut.endswith("]") else brut
            return nom in tableau.hotes

        def do_GET(self) -> None:  # noqa: N802 (nom imposé par http.server)
            if not self._hote_connu():
                return self._erreur("Adresse refusée.", HTTPStatus.MISDIRECTED_REQUEST)
            url = urlsplit(self.path)
            if url.path in tableau.lire:
                args = {k: v[-1] for k, v in parse_qs(url.query).items()}
                return self._executer(tableau.lire[url.path], args)
            self._fichier(url.path)

        def do_POST(self) -> None:  # noqa: N802
            taille = int(self.headers.get("Content-Length") or 0)
            if taille > CORPS_MAX:
                self.close_connection = True
                return self._erreur("Requête trop grosse.", 413)
            corps = self.rfile.read(taille)
            if not self._hote_connu():
                return self._erreur("Adresse refusée.", HTTPStatus.MISDIRECTED_REQUEST)
            jeton = self.headers.get("X-Tableau") or ""
            if not secrets.compare_digest(jeton.encode(), tableau.jeton.encode()):
                return self._erreur("Jeton absent ou périmé : rechargez la page.", 403)
            route = tableau.agir.get(urlsplit(self.path).path)
            if route is None:
                return self._erreur("Action inconnue.", 404)
            try:
                args = json.loads(corps or b"{}")
            except ValueError:
                return self._erreur("JSON illisible.", 400)
            if not isinstance(args, dict):
                return self._erreur("Un objet JSON est attendu.", 400)
            self._executer(route, args)

        def _executer(self, route: Route, args: dict) -> None:
            try:
                self._json({"ok": True, **(route(args) or {})})
            except Erreur as e:
                self._erreur(str(e), e.code)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:  # noqa: BLE001 - le tableau de bord doit survivre
                log.exception("erreur sur %s", self.path)
                self._erreur("Erreur interne, voir le terminal.", 500)

        def _fichier(self, chemin: str) -> None:
            nom = "index.html" if chemin == "/" else chemin.lstrip("/")
            cible = (tableau.dossier_web / nom).resolve()
            if not cible.is_relative_to(tableau.dossier_web) or not cible.is_file():
                return self._erreur("Introuvable.", 404)
            corps = cible.read_bytes()
            suffixe = cible.suffix.lower()
            if nom == "index.html":
                corps = corps.replace(b"{{JETON}}", tableau.jeton.encode())
            type_mime = TYPES.get(suffixe) or mimetypes.guess_type(nom)[0] or "application/octet-stream"
            cache = "max-age=86400" if suffixe == ".woff2" else "no-cache"
            self._entetes(200, type_mime, len(corps), cache)
            self.wfile.write(corps)

        def log_message(self, modele: str, *args: Any) -> None:
            log.debug("%s %s", self.address_string(), modele % args)

    return Gestionnaire
