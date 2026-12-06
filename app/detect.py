"""Détection automatique du type de cible saisie."""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

TYPES = {
    "email": "E-mail",
    "phone": "Téléphone",
    "siren": "SIREN / SIRET",
    "company": "Entreprise",
    "person": "Personne (dirigeant)",
    "address": "Adresse",
    "domain": "Domaine",
    "ip": "Adresse IP",
    "username": "Pseudo",
}

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
DOMAIN_RE = re.compile(
    r"^(?=.{4,253}$)(?!-)(?:[a-z0-9-]{1,63}\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$", re.I
)
PHONE_FR_RE = re.compile(r"^(?:\+33|0033|0)[1-9]\d{8}$")
PHONE_INTL_RE = re.compile(r"^(?:\+|00)[1-9]\d{6,14}$")
USERNAME_RE = re.compile(r"^@?[\w.\-]{2,40}$", re.U)
NAME_WORD_RE = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿ'’\-]{2,}$")
POSTCODE_RE = re.compile(r"\b(?:0[1-9]|[1-8]\d|9[0-8]|2[AB])\d{3}\b", re.I)
STREET_RE = re.compile(
    r"\b(rue|r\.|avenue|av\.?|bd|boulevard|bld|chemin|ch\.|place|pl\.|all[ée]e|impasse|imp\.|"
    r"route|rte|quai|cours|chauss[ée]e|faubourg|fbg|square|sq\.?|lieu[- ]dit|lotissement|"
    r"r[ée]sidence|hameau|passage|sentier|voie|esplanade|parvis|cit[ée])\b",
    re.I,
)


BUSINESS_RE = re.compile(
    r"\b(sas|sasu|sarl|eurl|sci|sa|snc|scop|gie|association|asso|soci[ée]t[ée]|ets|[ée]tablissements?|"
    r"boulangerie|p[âa]tisserie|boucherie|pharmacie|garage|restaurant|brasserie|caf[ée]|h[ôo]tel|"
    r"cabinet|agence|groupe|holding|immobili[eè]re?|transports?|b[âa]timent|btp|conseil|consulting|"
    r"services?|cr[èe]che|[ée]cole|clinique|mairie|commune|syndicat|club|fondation|mutuelle|banque|"
    r"assurances?|auto|taxi|ambulances?|coiffure|institut|studio|atelier|ferme|domaine|ch[âa]teau|"
    r"camping|bar|tabac|pizzeria|traiteur|plomberie|[ée]lectricit[ée]|menuiserie|ma[çc]onnerie)\b",
    re.I,
)


def digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def luhn_ok(num: str) -> bool:
    if not num.isdigit():
        return False
    total = 0
    for i, ch in enumerate(reversed(num)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def normalize_phone(s: str) -> str:
    return re.sub(r"[\s.\-()/]", "", s.strip())


def detect(query: str) -> dict:
    """Retourne {"type": principal, "also": [types secondaires], "value": valeur normalisée}."""
    q = query.strip()
    if not q:
        return {"type": "username", "also": [], "value": q}

    # URL -> domaine
    if re.match(r"^https?://", q, re.I):
        host = urlparse(q).hostname or q
        return {"type": "domain", "also": [], "value": host.lower().removeprefix("www.")}

    if EMAIL_RE.match(q):
        return {"type": "email", "also": [], "value": q.lower()}

    # IP
    try:
        ipaddress.ip_address(q)
        return {"type": "ip", "also": [], "value": q}
    except ValueError:
        pass

    compact = normalize_phone(q)
    if PHONE_FR_RE.match(compact):
        return {"type": "phone", "also": [], "value": compact}

    d = digits(q)
    only_digits_and_spaces = re.fullmatch(r"[\d\s.]+", q) is not None
    if only_digits_and_spaces and len(d) in (9, 14):
        # SIREN (9) / SIRET (14). La Poste (356000000) a des SIRET hors Luhn.
        return {"type": "siren", "also": [], "value": d}

    if PHONE_INTL_RE.match(compact):
        return {"type": "phone", "also": [], "value": compact}

    if " " not in q and DOMAIN_RE.match(q):
        return {"type": "domain", "also": [], "value": q.lower().removeprefix("www.")}

    has_postcode = POSTCODE_RE.search(q) is not None
    has_street = STREET_RE.search(q) is not None
    starts_num = re.match(r"^\d{1,4}\s?(bis|ter|b|t)?\b", q, re.I) is not None
    if (has_street and (starts_num or has_postcode)) or (has_postcode and len(q.split()) >= 2):
        return {"type": "address", "also": [], "value": q}

    words = q.split()
    if len(words) == 1 and USERNAME_RE.match(q):
        return {"type": "username", "also": ["company"], "value": q.lstrip("@")}

    if 2 <= len(words) <= 4 and all(NAME_WORD_RE.match(w) for w in words) and not BUSINESS_RE.search(q):
        return {"type": "person", "also": ["company"], "value": q}

    return {"type": "company", "also": [], "value": q}
