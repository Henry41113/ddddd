"""Générateur de requêtes avancées (« dorks ») ciblées sur la France.

Aucune requête n'est envoyée par le serveur : on fabrique des liens que
l'utilisateur ouvre lui-même sur son iPhone (Google / Bing / DuckDuckGo).
"""
from __future__ import annotations

from urllib.parse import quote_plus

from ..events import card, link


def google(q: str) -> str:
    # gl/hl/cr : résultats localisés France
    return f"https://www.google.com/search?q={quote_plus(q)}&gl=fr&hl=fr&cr=countryFR"


def bing(q: str) -> str:
    return f"https://www.bing.com/search?q={quote_plus(q)}&cc=FR&setlang=fr"


def ddg(q: str) -> str:
    return f"https://duckduckgo.com/?q={quote_plus(q)}&kl=fr-fr"


def _dork_card(module: str, title: str, dorks: list[tuple[str, str]]) -> dict:
    items = []
    for label, q in dorks:
        items.append(
            {
                "label": label,
                "value": q,
                "links": [link("Google", google(q)), link("Bing", bing(q)), link("DDG", ddg(q))],
            }
        )
    return card(module, "Dorks (moteurs de recherche, zone FR)", title, items=items, level="dim")


def for_username(u: str) -> dict:
    return _dork_card(
        "dorks",
        f"Recherches web : {u}",
        [
            ("Mention exacte", f'"{u}"'),
            ("Réseaux sociaux", f'"{u}" (site:instagram.com OR site:tiktok.com OR site:x.com OR site:facebook.com)'),
            ("Forums FR", f'"{u}" (site:jeuxvideo.com OR site:forum.hardware.fr OR site:reddit.com/r/france)'),
            ("Pastes / fuites publiques", f'"{u}" (site:pastebin.com OR site:ghostbin.com OR site:rentry.co)'),
            ("Code", f'"{u}" (site:github.com OR site:gitlab.com)'),
        ],
    )


def for_email(e: str) -> dict:
    local, _, domain = e.partition("@")
    return _dork_card(
        "dorks",
        f"Recherches web : {e}",
        [
            ("Mention exacte", f'"{e}"'),
            ("Documents (PDF, DOC, XLS)", f'"{e}" (filetype:pdf OR filetype:doc OR filetype:xls OR filetype:xlsx)'),
            ("Sites .fr", f'"{e}" site:.fr'),
            ("Pastes", f'"{e}" (site:pastebin.com OR site:rentry.co)'),
            ("Identifiant (partie locale)", f'"{local}" -"{domain}"'),
        ],
    )


def phone_variants(national: str) -> list[str]:
    """0612345678 -> différentes écritures courantes en France."""
    n = national
    if len(n) != 10:
        return [n]
    pairs = " ".join(n[i : i + 2] for i in range(0, 10, 2))
    dots = ".".join(n[i : i + 2] for i in range(0, 10, 2))
    intl = "+33" + n[1:]
    intl_sp = "+33 " + n[1] + " " + " ".join(n[i : i + 2] for i in range(2, 10, 2))
    return [n, pairs, dots, intl, intl_sp]


def for_phone(national: str) -> dict:
    variants = phone_variants(national)
    any_variant = " OR ".join(f'"{v}"' for v in variants)
    return _dork_card(
        "dorks",
        f"Recherches web : {variants[1] if len(variants) > 1 else national}",
        [
            ("Toutes écritures", any_variant),
            ("Annonces (Leboncoin, etc.)", f"({any_variant}) (site:leboncoin.fr OR site:paruvendu.fr)"),
            ("Signalements arnaque / spam", f"({any_variant}) (arnaque OR spam OR démarchage)"),
            ("Annuaires & PDF", f"({any_variant}) (filetype:pdf OR site:pagesjaunes.fr)"),
        ],
    )


def for_person(name: str) -> dict:
    return _dork_card(
        "dorks",
        f"Recherches web : {name}",
        [
            ("Mention exacte FR", f'"{name}" site:.fr'),
            ("LinkedIn (profils FR)", f'"{name}" site:fr.linkedin.com/in'),
            ("Registres & entreprises", f'"{name}" (site:societe.com OR site:pappers.fr OR site:verif.com OR site:infogreffe.fr)'),
            ("Presse régionale", f'"{name}" (site:ouest-france.fr OR site:leparisien.fr OR site:ladepeche.fr OR site:lavoixdunord.fr OR site:leprogres.fr)'),
            ("Documents publics (PDF)", f'"{name}" filetype:pdf site:.fr'),
            ("Journal officiel / annonces", f'"{name}" (site:journal-officiel.gouv.fr OR site:bodacc.fr)'),
        ],
    )


def for_company(name: str) -> dict:
    return _dork_card(
        "dorks",
        f"Recherches web : {name}",
        [
            ("Fiches entreprise", f'"{name}" (site:societe.com OR site:pappers.fr OR site:infogreffe.fr OR site:verif.com)'),
            ("Avis clients", f'"{name}" (avis OR arnaque OR litige)'),
            ("Offres d'emploi", f'"{name}" (site:welcometothejungle.com OR site:indeed.fr OR site:fr.linkedin.com/jobs)'),
            ("Documents (PDF)", f'"{name}" filetype:pdf'),
            ("Presse", f'"{name}" (site:lesechos.fr OR site:usine-digitale.fr OR site:bfmtv.com)'),
        ],
    )


def for_domain(domain: str) -> dict:
    return _dork_card(
        "dorks",
        f"Recherches web : {domain}",
        [
            ("Pages indexées", f"site:{domain}"),
            ("Sous-domaines", f"site:*.{domain} -site:www.{domain}"),
            ("Documents exposés", f"site:{domain} (filetype:pdf OR filetype:docx OR filetype:xlsx OR filetype:csv)"),
            ("Pages de connexion", f"site:{domain} (inurl:login OR inurl:admin OR intitle:connexion)"),
            ("Mentions externes", f'"{domain}" -site:{domain}'),
        ],
    )
