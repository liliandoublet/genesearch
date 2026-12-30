"""Détection des refus : page de défi anti-robot, 403, limitation de débit.

Certains sites servent leur page de défi avec un code 200. Sans ce contrôle, elle serait
enregistrée comme une image. Un refus arrête le traitement : rien ici ne cherche à le passer.
"""

from collections.abc import Mapping

_MARQUEURS = (
    "making sure you're not a bot",  # Anubis
    "/.within.website/x/",  # Anubis
    "this website requires js enabled and cookies",  # Isère, FranceArchives
)
_COOKIE_DEFI = "bot_mitigation_cookie"


class Blocked(Exception):
    """Le site refuse le robot. Ne pas réessayer."""


class RateLimited(Exception):
    """Le site demande de ralentir."""

    def __init__(self, message: str, attente: float | None = None) -> None:
        super().__init__(message)
        self.attente = attente


def is_blocked(status: int, headers: Mapping[str, str], body: bytes) -> str | None:
    """Renvoie le motif du blocage, ou ``None`` si la réponse est normale."""
    if status in (401, 403):
        return f"HTTP {status}"
    if not body[:512].lstrip().startswith(b"<"):
        return None
    texte = body[:8192].decode("utf-8", errors="replace").lower().replace("&#39;", "'")
    if any(marqueur in texte for marqueur in _MARQUEURS):
        return "page de défi anti-robot"
    if _COOKIE_DEFI in headers.get("set-cookie", "").lower():
        return "cookie de défi anti-robot"
    return None
