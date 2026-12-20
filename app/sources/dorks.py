"""Générateur de requêtes avancées (« dorks ») ciblées sur la France.

Aucune requête n'est envoyée par le serveur : on fabrique des liens que
l'utilisateur ouvre lui-même (Google, Bing, DuckDuckGo, Qwant).

Le moteur autonome (app/static/engine.js, objet DORKS) produit exactement
les mêmes requêtes : tests/test_dorks.py vérifie la parité des deux versions.
"""
from __future__ import annotations

import re
from urllib.parse import quote

from ..events import card, link

SOURCE = "Dorks (moteurs de recherche, zone FR)"


# ---------------------------------------------------------------- moteurs

def _q(q: str) -> str:
    # même encodage que encodeURIComponent côté navigateur
    return quote(q, safe="-_.!~*'()")


def google(q: str) -> str:
    # gl/hl/cr : résultats localisés France
    return f"https://www.google.com/search?q={_q(q)}&gl=fr&hl=fr&cr=countryFR"


def bing(q: str) -> str:
    return f"https://www.bing.com/search?q={_q(q)}&cc=FR&setlang=fr"


def ddg(q: str) -> str:
    return f"https://duckduckgo.com/?q={_q(q)}&kl=fr-fr"


def qwant(q: str) -> str:
    return f"https://www.qwant.com/?q={_q(q)}&l=fr&locale=fr_FR"


ENGINES = {"Google": google, "Bing": bing, "DDG": ddg, "Qwant": qwant}
ALL = tuple(ENGINES)


# ---------------------------------------------------------------- briques

def clean(s: str) -> str:
    """Retire les guillemets et espaces superflus (évite de casser la requête)."""
    return re.sub(r"\s+", " ", str(s or "").replace('"', " ")).strip()


def quoted(s: str) -> str:
    return f'"{clean(s)}"'


def any_of(values: list[str]) -> str:
    """("a" OR "b") ou "a" s'il n'y a qu'une valeur."""
    vals = list(dict.fromkeys(quoted(v) for v in values if clean(v)))
    return vals[0] if len(vals) == 1 else "(" + " OR ".join(vals) + ")"


def sites(*domains: str) -> str:
    return "(" + " OR ".join(f"site:{d}" for d in domains) + ")"


PASTES = sites("pastebin.com", "rentry.co", "justpaste.it", "controlc.com")
PRESSE = sites(
    "ouest-france.fr", "sudouest.fr", "ladepeche.fr", "leparisien.fr", "lavoixdunord.fr",
    "leprogres.fr", "ledauphine.com", "letelegramme.fr", "nicematin.com", "dna.fr",
)
REGISTRES = sites("societe.com", "pappers.fr", "infogreffe.fr", "verif.com", "annuaire-entreprises.data.gouv.fr")
WEBMAILS_FR = '("@gmail.com" OR "@hotmail.fr" OR "@outlook.fr" OR "@orange.fr" OR "@free.fr" OR "@yahoo.fr")'

DEPARTEMENTS = {"01": "Ain", "02": "Aisne", "03": "Allier", "04": "Alpes-de-Haute-Provence", "05": "Hautes-Alpes", "06": "Alpes-Maritimes", "07": "Ardèche", "08": "Ardennes", "09": "Ariège", "10": "Aube", "11": "Aude", "12": "Aveyron", "13": "Bouches-du-Rhône", "14": "Calvados", "15": "Cantal", "16": "Charente", "17": "Charente-Maritime", "18": "Cher", "19": "Corrèze", "2A": "Corse-du-Sud", "2B": "Haute-Corse", "21": "Côte-d'Or", "22": "Côtes-d'Armor", "23": "Creuse", "24": "Dordogne", "25": "Doubs", "26": "Drôme", "27": "Eure", "28": "Eure-et-Loir", "29": "Finistère", "30": "Gard", "31": "Haute-Garonne", "32": "Gers", "33": "Gironde", "34": "Hérault", "35": "Ille-et-Vilaine", "36": "Indre", "37": "Indre-et-Loire", "38": "Isère", "39": "Jura", "40": "Landes", "41": "Loir-et-Cher", "42": "Loire", "43": "Haute-Loire", "44": "Loire-Atlantique", "45": "Loiret", "46": "Lot", "47": "Lot-et-Garonne", "48": "Lozère", "49": "Maine-et-Loire", "50": "Manche", "51": "Marne", "52": "Haute-Marne", "53": "Mayenne", "54": "Meurthe-et-Moselle", "55": "Meuse", "56": "Morbihan", "57": "Moselle", "58": "Nièvre", "59": "Nord", "60": "Oise", "61": "Orne", "62": "Pas-de-Calais", "63": "Puy-de-Dôme", "64": "Pyrénées-Atlantiques", "65": "Hautes-Pyrénées", "66": "Pyrénées-Orientales", "67": "Bas-Rhin", "68": "Haut-Rhin", "69": "Rhône", "70": "Haute-Saône", "71": "Saône-et-Loire", "72": "Sarthe", "73": "Savoie", "74": "Haute-Savoie", "75": "Paris", "76": "Seine-Maritime", "77": "Seine-et-Marne", "78": "Yvelines", "79": "Deux-Sèvres", "80": "Somme", "81": "Tarn", "82": "Tarn-et-Garonne", "83": "Var", "84": "Vaucluse", "85": "Vendée", "86": "Vienne", "87": "Haute-Vienne", "88": "Vosges", "89": "Yonne", "90": "Territoire de Belfort", "91": "Essonne", "92": "Hauts-de-Seine", "93": "Seine-Saint-Denis", "94": "Val-de-Marne", "95": "Val-d'Oise", "971": "Guadeloupe", "972": "Martinique", "973": "Guyane", "974": "La Réunion", "976": "Mayotte"}


def dork(label: str, query: str, engines: tuple[str, ...] = ALL) -> dict:
    return {"label": label, "value": query, "links": [link(e, ENGINES[e](query)) for e in engines]}


def _card(title: str, items: list[dict]) -> dict:
    return card("dorks", SOURCE, title, items=items, level="dim")


def _zone(target: str, dep: str | None) -> list[dict]:
    """Requête limitée au département choisi dans les réglages."""
    code = (dep or "").strip().upper()
    nom = DEPARTEMENTS.get(code)
    if not nom:
        return []
    return [dork(f"Zone : {nom} ({code})", f'{target} "{nom}"')]


def swap_name(name: str) -> str:
    """« Jean Dupont » -> « Dupont Jean » (nom de famille en premier, usage des registres)."""
    words = clean(name).split(" ")
    return " ".join([words[-1], *words[:-1]]) if len(words) >= 2 else clean(name)


def tva_number(siren: str) -> str:
    """Numéro de TVA intracommunautaire français déduit du SIREN."""
    key = (12 + 3 * (int(siren) % 97)) % 97
    return f"FR{key:02d}{siren}"


# ---------------------------------------------------------------- par type de cible

def for_username(u: str) -> dict:
    u = clean(u).lstrip("@")
    U = quoted(u)
    return _card(f"Recherches web : {u}", [
        dork("Mention exacte", U),
        dork("Profils sur les réseaux sociaux", f"{U} " + sites("instagram.com", "tiktok.com", "x.com", "facebook.com", "youtube.com", "twitch.tv", "snapchat.com")),
        dork("Pseudo dans l'adresse d'une page", f'inurl:"{u}"'),
        dork("Forums et communautés FR", f"{U} " + sites("jeuxvideo.com", "forum.hardware.fr", "reddit.com", "commentcamarche.net", "doctissimo.fr")),
        dork("Jeux vidéo", f"{U} " + sites("steamcommunity.com", "chess.com", "lichess.org", "speedrun.com")),
        dork("Code et technique", f"{U} " + sites("github.com", "gitlab.com", "stackoverflow.com", "npmjs.com")),
        dork("Pastes publics", f"{U} {PASTES}"),
        dork("Adresse e-mail associée", f"{U} {WEBMAILS_FR}"),
    ])


def for_email(e: str, webmail: bool = True) -> dict:
    e = clean(e).lower()
    local, _, domain = e.partition("@")
    E = quoted(e)
    host, _, tld = domain.rpartition(".")
    items = [
        dork("Mention exacte", E),
        dork("Écritures masquées (anti-spam)", any_of([f"{local} at {domain}", f"{local} [at] {domain}", f"{local} at {host} dot {tld}"])),
        dork("Documents (PDF, Word, Excel)", f"{E} (filetype:pdf OR filetype:doc OR filetype:docx OR filetype:xls OR filetype:xlsx OR filetype:csv)"),
        dork("Profils et réseaux", f"{E} " + sites("linkedin.com", "facebook.com", "x.com", "github.com")),
        dork("Sites français", f"{E} site:.fr"),
        dork("Pastes publics", f"{E} {PASTES}"),
    ]
    if len(local) >= 4:
        items.append(dork("Même identifiant ailleurs", f'"{local}" -"{domain}"'))
    if not webmail:
        items.append(dork("Identifiant sur le site du domaine", f'site:{domain} "{local}"'))
        items.append(dork("Autres adresses du domaine", f'"@{domain}" -{E}'))
    return _card(f"Recherches web : {e}", items)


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
    v = phone_variants(national)
    every = any_of(v)
    # 3 écritures les plus courantes : les requêtes combinées restent sous la limite de 32 mots de Google
    core = any_of([v[1], v[0], v[2]] if len(v) > 2 else v)
    return _card(f"Recherches web : {v[1] if len(v) > 1 else national}", [
        dork("Toutes écritures", every),
        dork("Annuaires", f"{core} " + sites("pagesjaunes.fr", "118712.fr", "annuaire.118000.fr", "annu.com")),
        dork("Signalements spam / arnaque", f"{core} (site:tellows.fr OR site:doisjerepondre.fr OR site:numeroinconnu.fr OR arnaque OR démarchage)"),
        dork("Petites annonces", f"{core} " + sites("leboncoin.fr", "paruvendu.fr", "lacentrale.fr", "pap.fr")),
        dork("Sites professionnels", f'{core} ("mentions légales" OR "nous contacter" OR siret)'),
        dork("Réseaux sociaux", f"{core} " + sites("facebook.com", "instagram.com", "x.com", "linkedin.com")),
        dork("Documents (PDF, Excel)", f"{core} (filetype:pdf OR filetype:xls OR filetype:xlsx)"),
    ])


def for_phone_intl(e164: str) -> dict:
    digits = e164.lstrip("+")
    every = any_of([f"+{digits}", f"00{digits}", digits])
    return _card(f"Recherches web : +{digits}", [
        dork("Toutes écritures", every),
        dork("Signalements spam / arnaque", f"{every} (spam OR scam OR arnaque OR site:tellows.fr)"),
        dork("Réseaux sociaux", f"{every} " + sites("facebook.com", "instagram.com", "x.com", "linkedin.com")),
        dork("Documents (PDF)", f"{every} filetype:pdf"),
    ])


def for_person(name: str, dep: str | None = None) -> dict:
    name = clean(name)
    N = any_of([name, swap_name(name)])
    return _card(f"Recherches web : {name}", [
        dork("Mention exacte (deux ordres)", N),
        dork("LinkedIn", f"{N} site:linkedin.com/in"),
        dork("Réseaux sociaux", f"{N} " + sites("facebook.com", "instagram.com", "x.com", "tiktok.com")),
        dork("Anciens élèves (Copains d'avant)", f"{N} site:copainsdavant.linternaute.com"),
        dork("Registres et entreprises", f"{N} {REGISTRES}"),
        dork("Presse régionale", f"{N} {PRESSE}"),
        dork("Journal officiel et annonces", f"{N} " + sites("journal-officiel.gouv.fr", "bodacc.fr", "legifrance.gouv.fr")),
        dork("Généalogie et avis de décès", f"{N} " + sites("geneanet.org", "libramemoria.com", "avis-de-deces.net")),
        dork("Documents (PDF)", f"{N} filetype:pdf"),
        *_zone(N, dep),
    ])


def for_company(name: str, dep: str | None = None) -> dict:
    name = clean(name)
    N = quoted(name)
    return _card(f"Recherches web : {name}", [
        dork("Fiches entreprise", f"{N} {REGISTRES}"),
        dork("Site officiel et mentions légales", f'{N} ("mentions légales" OR RCS OR SIRET)'),
        dork("Avis clients", f"{N} (site:trustpilot.com OR site:avis-verifies.com OR site:pagesjaunes.fr OR avis)"),
        dork("Litiges et signalements", f'{N} (arnaque OR escroquerie OR litige OR "mise en demeure" OR plainte)'),
        dork("Procédures collectives", f'{N} ("redressement judiciaire" OR "liquidation judiciaire" OR "procédure de sauvegarde")'),
        dork("Marchés publics", f"{N} " + sites("boamp.fr", "marches-publics.gouv.fr", "francemarches.com")),
        dork("Réseaux et recrutement", f"{N} " + sites("linkedin.com/company", "welcometothejungle.com", "indeed.fr")),
        dork("Presse économique", f"{N} " + sites("lesechos.fr", "latribune.fr", "challenges.fr", "usine-digitale.fr", "journaldunet.com", "bfmtv.com")),
        dork("Documents (PDF, présentations)", f"{N} (filetype:pdf OR filetype:ppt OR filetype:pptx)"),
        *_zone(N, dep),
    ])


def for_siren(value: str) -> dict:
    digits = re.sub(r"\D", "", value)
    siren = digits[:9]
    spaced = f"{siren[:3]} {siren[3:6]} {siren[6:]}"
    nums = [siren, spaced] + ([digits] if len(digits) == 14 else [])
    S = any_of(nums)
    tva = tva_number(siren)
    return _card(f"Recherches web : SIREN {spaced}", [
        dork("Numéro dans les pages", S),
        dork(f"TVA intracommunautaire ({tva})", quoted(tva)),
        dork("Mentions légales, factures, CGV", f'{S} ("mentions légales" OR facture OR devis OR CGV)'),
        dork("Marchés publics", f"{S} " + sites("boamp.fr", "marches-publics.gouv.fr", "data.gouv.fr")),
        dork("Annonces et décisions officielles", f"{S} " + sites("bodacc.fr", "journal-officiel.gouv.fr", "legifrance.gouv.fr")),
        dork("Documents (PDF)", f"{S} filetype:pdf"),
    ])


def for_address(street: str, city: str, postcode: str = "") -> dict | None:
    """Requêtes sur une adresse normalisée par la BAN (voie + commune)."""
    street, city = clean(street), clean(city)
    if not street or not city or street.lower() == city.lower():
        return None
    A = f"{quoted(street)} {quoted(city)}"
    return _card(f"Recherches web : {street}, {city}", [
        dork("Adresse exacte", f"{quoted(street)} {any_of([postcode, city]) if postcode else quoted(city)}"),
        dork("Annonces immobilières", f"{A} " + sites("leboncoin.fr", "seloger.com", "pap.fr", "bienici.com", "logic-immo.com")),
        dork("Entreprises à cette adresse", f"{A} " + sites("societe.com", "pappers.fr", "verif.com", "pagesjaunes.fr")),
        dork("Urbanisme et délibérations (PDF)", f'{A} (permis OR "conseil municipal" OR arrêté) filetype:pdf'),
        dork("Presse locale", f"{A} {PRESSE}"),
    ])


def for_ip(ip: str) -> dict:
    I = quoted(ip)
    return _card(f"Recherches web : {ip}", [
        dork("Mention exacte", I),
        dork("Sites hébergés sur cette IP (Bing)", f"ip:{ip}", ("Bing",)),
        dork("Listes noires et signalements", f"{I} (site:abuseipdb.com OR site:talosintelligence.com OR site:spamhaus.org OR spam OR abuse)"),
        dork("Journaux et pastes", f"{I} (site:pastebin.com OR site:github.com OR filetype:log OR filetype:txt)"),
    ])


def for_domain(domain: str) -> dict:
    d = clean(domain).lower()
    D = quoted(d)
    return _card(f"Recherches web : {d}", [
        dork("Pages indexées", f"site:{d}"),
        dork("Sous-domaines", f"site:*.{d} -site:www.{d}"),
        dork("Documents publiés", f"site:{d} (filetype:pdf OR filetype:doc OR filetype:docx OR filetype:xls OR filetype:xlsx OR filetype:csv OR filetype:ppt)"),
        dork("Pages de connexion", f"site:{d} (inurl:login OR inurl:admin OR inurl:connexion OR intitle:connexion)"),
        dork("Répertoires ouverts", f'site:{d} intitle:"index of"'),
        dork("Adresses e-mail du domaine", f'"@{d}" -site:{d}'),
        dork("Mentions externes", f"{D} -site:{d}"),
        dork("Avis et signalements", f"{D} (arnaque OR escroquerie OR avis OR phishing)"),
        dork("Code et dépôts", f"{D} " + sites("github.com", "gitlab.com", "bitbucket.org")),
        dork("Pastes publics", f"{D} {PASTES}"),
    ])
