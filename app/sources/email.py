"""E-mail : holehe (inscriptions sur 120+ sites), Gravatar, MX, fournisseur, dorks."""
from __future__ import annotations

import asyncio
import hashlib
import re

import httpx

from .. import net
from ..events import Emit, card, link, log, pivot, progress
from . import dorks

PROVIDERS = {
    "gmail.com": "Google Gmail",
    "googlemail.com": "Google Gmail",
    "outlook.fr": "Microsoft Outlook",
    "outlook.com": "Microsoft Outlook",
    "hotmail.fr": "Microsoft Hotmail",
    "hotmail.com": "Microsoft Hotmail",
    "live.fr": "Microsoft Live",
    "live.com": "Microsoft Live",
    "msn.com": "Microsoft MSN",
    "yahoo.fr": "Yahoo",
    "yahoo.com": "Yahoo",
    "icloud.com": "Apple iCloud",
    "me.com": "Apple iCloud",
    "mac.com": "Apple iCloud",
    "orange.fr": "Orange (FAI français)",
    "wanadoo.fr": "Orange / Wanadoo (FAI français, ancienne adresse)",
    "free.fr": "Free (FAI français)",
    "sfr.fr": "SFR (FAI français)",
    "neuf.fr": "SFR / Neuf (FAI français, ancienne adresse)",
    "club-internet.fr": "SFR / Club Internet (ancienne adresse)",
    "bbox.fr": "Bouygues Telecom (FAI français)",
    "laposte.net": "La Poste (webmail français)",
    "aliceadsl.fr": "Alice / Free (ancienne adresse)",
    "numericable.fr": "Numericable / SFR (ancienne adresse)",
    "gmx.fr": "GMX",
    "gmx.com": "GMX",
    "protonmail.com": "Proton Mail (chiffré)",
    "proton.me": "Proton Mail (chiffré)",
    "pm.me": "Proton Mail (chiffré)",
    "tutanota.com": "Tuta (chiffré)",
    "aol.com": "AOL",
    "yandex.ru": "Yandex",
    "mail.ru": "Mail.ru",
}

DISPOSABLE = {
    "yopmail.com", "yopmail.fr", "yopmail.net", "jetable.org", "mailinator.com", "guerrillamail.com",
    "10minutemail.com", "trashmail.com", "temp-mail.org", "tempmail.com", "throwawaymail.com",
    "getnada.com", "maildrop.cc", "sharklasers.com", "dispostable.com", "mail-temporaire.fr",
    "spamgourmet.com", "mohmal.com", "emailondeck.com", "fakeinbox.com", "mailnesia.com",
}

# Modules holehe qui déclenchent une procédure de récupération de mot de passe
# (peuvent alerter la personne) : exclus.
HOLEHE_EXCLUDED = {"adobe", "mail_ru", "odnoklassniki", "samsung"}

_holehe_funcs = None


def _load_holehe():
    global _holehe_funcs
    if _holehe_funcs is None:
        try:
            from holehe.core import get_functions, import_submodules

            mods = import_submodules("holehe.modules")
            funcs = get_functions(mods)
            _holehe_funcs = [f for f in funcs if f.__name__ not in HOLEHE_EXCLUDED]
        except Exception:  # holehe absent
            _holehe_funcs = []
    return _holehe_funcs


async def holehe_scan(email: str, emit: Emit) -> None:
    funcs = _load_holehe()
    if not funcs:
        await emit(log("email", "holehe non installé : module ignoré", "warn"))
        return
    await emit(log("email", f"holehe ← {len(funcs)} sites (sans récupération de mot de passe)"))
    out: list[dict] = []
    done = 0
    found = 0
    sem = asyncio.Semaphore(25)

    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:

        async def one(fn):
            nonlocal done, found
            local: list[dict] = []
            async with sem:
                try:
                    await asyncio.wait_for(fn(email, client, local), timeout=15)
                except Exception:
                    local.append({"name": fn.__name__, "domain": fn.__name__, "rateLimit": True, "exists": False})
            out.extend(local)
            done += 1
            if any(r.get("exists") for r in local):
                found += 1
                r = local[0]
                await emit(log("email", f"[+] {r.get('domain')}", "ok"))
            if done % 5 == 0 or done == len(funcs):
                await emit(progress("email", done, len(funcs), found, fn.__name__))

        await asyncio.gather(*(one(f) for f in funcs))

    hits = [r for r in out if r.get("exists")]
    limited = [r for r in out if r.get("rateLimit")]
    items = []
    for r in sorted(hits, key=lambda x: x.get("domain", "")):
        extra = [x for x in (r.get("emailrecovery"), r.get("phoneNumber"), r.get("others") and str(r.get("others"))) if x]
        items.append(
            {
                "label": r.get("domain") or r.get("name"),
                "value": " · ".join(extra),
                "links": [link("Ouvrir", f"https://{r.get('domain')}")] if r.get("domain") else None,
            }
        )
    await emit(
        card(
            "email",
            "holehe (vérification d'inscription)",
            f"Compte détecté sur {len(hits)} site(s)",
            subtitle=f"{len(out)} sites testés · {len(limited)} bloqués / limités",
            items=items or None,
            level="ok" if hits else "dim",
            text=None if hits else "Aucun compte détecté (ou sites limitant les requêtes).",
        )
    )


async def gravatar(email: str, emit: Emit) -> None:
    h = hashlib.sha256(email.strip().lower().encode()).hexdigest()
    try:
        d = await net.get_json(f"https://api.gravatar.com/v3/profiles/{h}", retries=1, ok_404=True, timeout=8)
    except net.SourceError as e:
        await emit(log("email", f"Gravatar : {e}", "warn"))
        return
    if not d:
        await emit(log("email", "Gravatar → aucun profil public", "warn"))
        return
    await emit(log("email", "Gravatar → profil public trouvé", "ok"))
    accounts = d.get("verified_accounts") or []
    pivots = []
    items = []
    for a in accounts:
        items.append({"label": a.get("service_label") or a.get("service_type"), "value": a.get("url", ""), "links": [link("Ouvrir", a["url"])] if a.get("url") else None})
    if d.get("profile_url"):
        slug = d["profile_url"].rstrip("/").rsplit("/", 1)[-1]
        if slug:
            pivots.append(pivot("username", slug, f"👤 {slug}"))
    await emit(
        card(
            "email",
            "Gravatar",
            d.get("display_name") or "Profil Gravatar",
            subtitle=d.get("location"),
            fields=[
                ("Nom", d.get("display_name")),
                ("Lieu", d.get("location")),
                ("Poste", d.get("job_title")),
                ("Société", d.get("company")),
                ("Bio", d.get("description")),
                ("Pronoms", d.get("pronouns")),
            ],
            items=items or None,
            pivots=pivots,
            links=[link("Profil", d["profile_url"])] if d.get("profile_url") else None,
            text=None,
        )
        | ({"image": d["avatar_url"]} if d.get("avatar_url") else {})
    )


async def mx_check(domain: str, emit: Emit) -> list[str]:
    try:
        d = await net.get_json("https://dns.google/resolve", {"name": domain, "type": "MX"}, retries=1, timeout=8)
    except net.SourceError:
        return []
    return [a.get("data", "") for a in d.get("Answer") or [] if a.get("type") == 15]


async def run(email: str, opts: dict, emit: Emit) -> None:
    email = email.strip().lower()
    local, _, domain = email.partition("@")
    provider = PROVIDERS.get(domain)
    disposable = domain in DISPOSABLE
    mx = await mx_check(domain, emit)
    await emit(log("email", f"MX {domain} → {len(mx)} serveur(s)", "ok" if mx else "err"))

    tags = []
    if disposable:
        tags.append("JETABLE")
    if not mx:
        tags.append("DOMAINE SANS MX")
    if provider:
        tags.append("WEBMAIL")
    pivots = []
    if re.fullmatch(r"[a-z0-9._\-]{3,30}", local) and not local.isdigit():
        pivots.append(pivot("username", local, f"👤 pseudo « {local} »"))
        cleaned = re.sub(r"[._\-]?\d+$", "", local)
        if cleaned != local and len(cleaned) >= 3:
            pivots.append(pivot("username", cleaned, f"👤 pseudo « {cleaned} »"))
        name_parts = [p for p in re.split(r"[._\-]", re.sub(r"\d+", "", local)) if len(p) > 1]
        if len(name_parts) == 2:
            full = " ".join(p.title() for p in name_parts)
            pivots.append(pivot("person", full, f"🪪 {full}"))
    if not provider and not disposable:
        pivots.append(pivot("domain", domain, f"🌐 {domain}"))

    await emit(
        card(
            "email",
            "Analyse de l'adresse",
            email,
            subtitle=provider or ("Adresse jetable" if disposable else f"Domaine privé : {domain}"),
            fields=[
                ("Identifiant", local),
                ("Domaine", domain),
                ("Fournisseur", provider or ("jetable" if disposable else "domaine personnel / entreprise")),
                ("Serveurs MX", mx),
            ],
            tags=tags,
            pivots=pivots,
            links=[
                link("Have I Been Pwned", "https://haveibeenpwned.com/"),
                link("Epieos", f"https://epieos.com/?q={email}&t=email"),
                link("IntelX", f"https://intelx.io/?s={email}"),
                link("Écrire", f"mailto:{email}"),
            ],
            level="warn" if disposable or not mx else "ok",
        )
    )

    for r in await asyncio.gather(gravatar(email, emit), holehe_scan(email, emit), return_exceptions=True):
        if isinstance(r, Exception):
            await emit(log("email", f"{type(r).__name__}: {r}", "err"))
    await emit(dorks.for_email(email, webmail=bool(provider or disposable)))
