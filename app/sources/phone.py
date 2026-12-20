"""Numéros de téléphone : analyse hors ligne (libphonenumber) + plan de numérotation français."""
from __future__ import annotations

import phonenumbers
from phonenumbers import PhoneNumberType, carrier, geocoder, timezone

from ..events import Emit, card, link, log
from . import dorks

TYPE_LABELS = {
    PhoneNumberType.FIXED_LINE: "Fixe",
    PhoneNumberType.MOBILE: "Mobile",
    PhoneNumberType.FIXED_LINE_OR_MOBILE: "Fixe ou mobile",
    PhoneNumberType.TOLL_FREE: "Numéro gratuit",
    PhoneNumberType.PREMIUM_RATE: "Numéro surtaxé",
    PhoneNumberType.SHARED_COST: "Coût partagé",
    PhoneNumberType.VOIP: "VoIP / box internet",
    PhoneNumberType.PERSONAL_NUMBER: "Numéro personnel",
    PhoneNumberType.PAGER: "Pager",
    PhoneNumberType.UAN: "Numéro universel",
    PhoneNumberType.VOICEMAIL: "Messagerie vocale",
    PhoneNumberType.UNKNOWN: "Inconnu",
}

ZONES_FR = {
    "1": "Île-de-France",
    "2": "Nord-Ouest (Bretagne, Normandie, Pays de la Loire, Centre) / La Réunion, Mayotte",
    "3": "Nord-Est (Hauts-de-France, Grand Est, Bourgogne-Franche-Comté)",
    "4": "Sud-Est (Auvergne-Rhône-Alpes, PACA, Occitanie Est, Corse)",
    "5": "Sud-Ouest (Nouvelle-Aquitaine, Occitanie Ouest) / Antilles, Guyane",
    "6": "Mobile",
    "7": "Mobile",
    "8": "Numéro spécial (services, gratuit ou surtaxé)",
    "9": "Non géographique (box internet / VoIP)",
}

# Plages réservées aux plateformes de démarchage commercial (décision ARCEP, depuis 2023)
DEMARCHAGE = ("0162", "0163", "0270", "0271", "0377", "0378", "0424", "0425", "0568", "0569", "0948", "0949")


def special_08(national: str) -> str | None:
    p = national[:4]
    if p in ("0800", "0801", "0802", "0803", "0804", "0805"):
        return "Appel gratuit (0800-0805)"
    if p.startswith("081"):
        return "Service à tarif modéré (081x)"
    if p.startswith("082"):
        return "Service à tarif majoré (082x)"
    if p.startswith("089"):
        return "Service surtaxé (089x)"
    return None


async def run(value: str, opts: dict, emit: Emit) -> None:
    await emit(log("phone", f"libphonenumber ← {value}"))
    try:
        n = phonenumbers.parse(value, "FR")
    except phonenumbers.NumberParseException as e:
        await emit(card("phone", "libphonenumber", "Numéro illisible", text=str(e), level="err"))
        return

    valid = phonenumbers.is_valid_number(n)
    ntype = phonenumbers.number_type(n)
    e164 = phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164)
    intl = phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    national_fmt = phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.NATIONAL)
    national = "0" + str(n.national_number) if n.country_code == 33 else str(n.national_number)
    region = phonenumbers.region_code_for_number(n)
    op = carrier.name_for_number(n, "fr")
    geo = geocoder.description_for_number(n, "fr")
    tz = ", ".join(timezone.time_zones_for_number(n))

    tags = ["VALIDE" if valid else "INVALIDE", TYPE_LABELS.get(ntype, "?").upper()]
    fields = [
        ("Format E.164", e164),
        ("International", intl),
        ("National", national_fmt),
        ("Pays", f"{region} (+{n.country_code})"),
        ("Type", TYPE_LABELS.get(ntype)),
        ("Opérateur d'origine", op or "non communiqué"),
        ("Localisation", geo),
        ("Fuseau", tz),
    ]

    level = "ok" if valid else "warn"
    notes = []
    if n.country_code == 33 and len(national) == 10:
        zone = ZONES_FR.get(national[1])
        fields.insert(5, ("Zone FR", zone))
        if national.startswith(DEMARCHAGE):
            tags.append("DÉMARCHAGE")
            level = "warn"
            notes.append("Plage réservée au démarchage commercial (ARCEP).")
        sp = special_08(national) if national.startswith("08") else None
        if sp:
            fields.insert(6, ("Tarification", sp))
        if op:
            notes.append("L'opérateur indiqué est l'attributaire d'origine : la portabilité peut l'avoir changé.")
    elif n.country_code != 33:
        tags.append("ÉTRANGER")

    await emit(log("phone", f"→ {TYPE_LABELS.get(ntype)} · {op or 'opérateur ?'} · {geo or region}", "ok" if valid else "warn"))

    wa = e164.lstrip("+")
    links = [
        link("Annuaire inversé (PagesJaunes)", f"https://www.pagesjaunes.fr/annuaireinverse/recherche?quoiqui={national}"),
        link("Tellows (avis spam)", f"https://www.tellows.fr/num/{national}"),
        link("Dois-je répondre ?", f"https://www.doisjerepondre.fr/numero-de-telephone/{national}"),
        link("WhatsApp", f"https://wa.me/{wa}"),
        link("Telegram", f"https://t.me/{e164}"),
        link("Signal", f"https://signal.me/#p/{e164}"),
        link("Appeler", f"tel:{e164}"),
    ]
    await emit(
        card(
            "phone",
            "libphonenumber + plan de numérotation ARCEP",
            intl,
            subtitle=geo or region,
            fields=fields,
            tags=tags,
            links=links,
            level=level,
            text=" ".join(notes) or None,
        )
    )
    if n.country_code == 33:
        await emit(dorks.for_phone(national))
    else:
        await emit(dorks.for_phone_intl(e164))
