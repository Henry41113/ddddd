"""Domaines & IP : RDAP (AFNIC pour .fr), DNS (DoH Google), certificats (crt.sh), géolocalisation IP."""
from __future__ import annotations

import asyncio
import ipaddress

from .. import net
from ..events import Emit, card, link, log, pivot
from . import dorks

DOH = "https://dns.google/resolve"
RDAP_FR = "https://rdap.nic.fr"
RDAP_ANY = "https://rdap.org"
RDAP_RIPE = "https://rdap.db.ripe.net"
FR_TLDS = ("fr", "re", "pm", "tf", "wf", "yt")
RR_TYPES = ["A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA", "CAA"]


def _vcard(entity: dict) -> dict:
    out: dict[str, str] = {}
    arr = entity.get("vcardArray") or [None, []]
    for item in arr[1] if len(arr) > 1 else []:
        try:
            key, _params, _t, val = item[0], item[1], item[2], item[3]
        except (IndexError, TypeError):
            continue
        if key in ("fn", "org", "email", "tel", "url"):
            out.setdefault(key, str(val).replace("tel:", ""))
        elif key == "adr" and isinstance(val, list):
            parts = []
            for v in val:
                if isinstance(v, list):
                    parts.extend(x for x in v if x)
                elif v:
                    parts.append(v)
            cc = item[1].get("cc") if isinstance(item[1], dict) else None
            out["adr"] = ", ".join(parts) + (f" ({cc})" if cc else "")
    return out


async def dns_records(domain: str, emit: Emit) -> dict[str, list[str]]:
    async def one(rr: str):
        try:
            d = await net.get_json(DOH, {"name": domain, "type": rr}, retries=1, timeout=8)
        except net.SourceError:
            return rr, []
        return rr, [a.get("data", "") for a in d.get("Answer") or [] if a.get("type") == _RR_CODES.get(rr)]

    res = dict(await asyncio.gather(*(one(rr) for rr in RR_TYPES)))
    found = {k: v for k, v in res.items() if v}
    await emit(log("domain", f"DNS → {sum(len(v) for v in found.values())} enregistrement(s)", "ok" if found else "warn"))
    if not found:
        await emit(card("domain", "DNS (DNS-over-HTTPS)", f"Aucun enregistrement DNS pour {domain}", level="warn"))
        return res

    pivots = [pivot("ip", ip) for ip in (found.get("A", []) + found.get("AAAA", []))[:6]]
    # Fournisseur mail
    mx = " ".join(found.get("MX", [])).lower()
    mail = None
    for needle, name in (
        ("google", "Google Workspace"),
        ("outlook", "Microsoft 365"),
        ("ovh", "OVHcloud"),
        ("gandi", "Gandi"),
        ("ionos", "IONOS"),
        ("orange", "Orange"),
        ("free.fr", "Free"),
        ("sfr", "SFR"),
        ("protonmail", "Proton Mail"),
        ("o2switch", "o2switch"),
        ("infomaniak", "Infomaniak"),
    ):
        if needle in mx:
            mail = name
            break
    txt = found.get("TXT", [])
    verif = [t.split("=")[0].strip('"') for t in txt if "verification" in t.lower() or "-site-verification" in t.lower()]
    spf = next((t for t in txt if "v=spf1" in t), None)
    dmarc_task = net.get_json(DOH, {"name": f"_dmarc.{domain}", "type": "TXT"}, retries=1, timeout=8)
    try:
        dm = await dmarc_task
        dmarc = next((a["data"] for a in dm.get("Answer") or [] if "DMARC" in a.get("data", "")), None)
    except net.SourceError:
        dmarc = None

    fields = [(rr, "\n".join(v)) for rr, v in found.items() if rr != "TXT"]
    fields += [("Messagerie", mail), ("SPF", spf), ("DMARC", dmarc or "absent"), ("Vérifications", verif or None)]
    await emit(
        card(
            "domain",
            "DNS (DNS-over-HTTPS Google)",
            f"DNS {domain}",
            fields=fields,
            items=[{"label": "TXT", "value": t} for t in txt[:12]] or None,
            pivots=pivots,
            links=[
                link("SecurityTrails", f"https://securitytrails.com/domain/{domain}/dns"),
                link("DNSDumpster", "https://dnsdumpster.com/"),
                link("ViewDNS (reverse IP)", f"https://viewdns.info/reverseip/?host={domain}&t=1"),
            ],
        )
    )
    return res


_RR_CODES = {"A": 1, "NS": 2, "CNAME": 5, "SOA": 6, "MX": 15, "TXT": 16, "AAAA": 28, "CAA": 257, "PTR": 12}


async def rdap_domain(domain: str, emit: Emit) -> None:
    tld = domain.rsplit(".", 1)[-1].lower()
    base = RDAP_FR if tld in FR_TLDS else RDAP_ANY
    # On interroge le domaine enregistré (2 derniers labels ; suffisant pour .fr/.com…)
    labels = domain.split(".")
    reg = ".".join(labels[-2:]) if len(labels) > 2 and labels[-2] not in ("co", "com", "gouv", "asso", "nom", "tm") else domain
    await emit(log("domain", f"RDAP ← {reg} ({'AFNIC' if base == RDAP_FR else 'rdap.org'})"))
    try:
        d = await net.get_json(f"{base}/domain/{reg}", retries=2, ok_404=True)
    except net.SourceError as e:
        await emit(log("domain", f"RDAP indisponible ({e})", "err"))
        return
    if not d:
        await emit(card("domain", "RDAP / WHOIS", f"{reg} : non enregistré ou introuvable", level="warn"))
        return
    events = {e.get("eventAction"): (e.get("eventDate") or "")[:10] for e in d.get("events") or []}
    fields = [
        ("Statut", d.get("status")),
        ("Création", events.get("registration")),
        ("Expiration", events.get("expiration")),
        ("Modifié", events.get("last changed")),
        ("Serveurs DNS", [ns.get("ldhName") for ns in d.get("nameservers") or []]),
    ]
    items = []
    pivots = []
    for ent in d.get("entities") or []:
        v = _vcard(ent)
        roles = ", ".join(ent.get("roles") or [])
        desc = " · ".join(x for x in (v.get("org") or v.get("fn"), v.get("adr"), v.get("email"), v.get("tel")) if x)
        if desc:
            items.append({"label": roles or "contact", "value": desc})
        email = v.get("email", "")
        if email and "@" in email and "o-w-o.info" not in email and "anonymised" not in email:
            pivots.append(pivot("email", email))
        org = v.get("org") or v.get("fn")
        if "registrant" in (ent.get("roles") or []) and org and len(org) > 2:
            pivots.append(pivot("company", org, f"🏢 {org}"))
    await emit(log("domain", f"RDAP → créé {events.get('registration', '?')}", "ok"))
    await emit(
        card(
            "domain",
            "RDAP (AFNIC)" if base == RDAP_FR else "RDAP",
            reg,
            subtitle="Données d'enregistrement (WHOIS)",
            fields=fields,
            items=items or None,
            pivots=pivots,
            links=[
                link("WHOIS AFNIC", f"https://www.afnic.fr/noms-de-domaine/tout-savoir/whois-trouver-un-nom-de-domaine/?domain={reg}") if base == RDAP_FR else link("who.is", f"https://who.is/whois/{reg}"),
                link("Archive (Wayback)", f"https://web.archive.org/web/*/{reg}"),
            ],
        )
    )


async def crtsh(domain: str, emit: Emit) -> None:
    await emit(log("domain", f"crt.sh ← certificats %.{domain}"))
    try:
        rows = await net.get_json("https://crt.sh/", {"q": f"%.{domain}", "output": "json"}, retries=1, timeout=35)
    except net.SourceError as e:
        await emit(log("domain", f"crt.sh lent ou indisponible ({e})", "warn"))
        return
    subs: set[str] = set()
    for r in rows or []:
        for name in str(r.get("name_value", "")).split("\n"):
            name = name.strip().lower().lstrip("*.")
            if name.endswith(domain) and name != domain:
                subs.add(name)
    await emit(log("domain", f"crt.sh → {len(subs)} sous-domaine(s)", "ok" if subs else "warn"))
    if subs:
        ordered = sorted(subs)
        await emit(
            card(
                "domain",
                "Certificate Transparency (crt.sh)",
                f"{len(subs)} sous-domaine(s)",
                items=[{"label": s, "value": "", "pivot": pivot("domain", s)} for s in ordered[:80]],
                links=[link("crt.sh", f"https://crt.sh/?q=%25.{domain}")],
            )
        )


async def run(domain: str, opts: dict, emit: Emit) -> None:
    domain = domain.lower().strip(".")
    results = await asyncio.gather(
        rdap_domain(domain, emit), dns_records(domain, emit), crtsh(domain, emit), return_exceptions=True
    )
    for r in results:
        if isinstance(r, Exception):
            await emit(log("domain", f"{type(r).__name__}: {r}", "err"))
    await emit(
        card(
            "domain",
            "Raccourcis",
            f"Analyse web : {domain}",
            links=[
                link("Site", f"https://{domain}"),
                link("URLScan", f"https://urlscan.io/search/#domain:{domain}"),
                link("VirusTotal", f"https://www.virustotal.com/gui/domain/{domain}"),
                link("BuiltWith", f"https://builtwith.com/{domain}"),
                link("Wayback Machine", f"https://web.archive.org/web/*/{domain}/*"),
                link("Shodan", f"https://www.shodan.io/search?query=hostname%3A{domain}"),
            ],
            level="dim",
        )
    )
    await emit(dorks.for_domain(domain))


# ---------------------------------------------------------------- IP


def _ptr_name(ip: str) -> str:
    return ipaddress.ip_address(ip).reverse_pointer


async def run_ip(ip: str, opts: dict, emit: Emit) -> None:
    addr = ipaddress.ip_address(ip)
    if addr.is_private or addr.is_loopback or addr.is_reserved or addr.is_link_local:
        await emit(card("ip", "Analyse locale", f"{ip} : adresse privée / réservée", text="Non routable sur Internet : aucune donnée publique.", level="warn"))
        return

    async def geo():
        await emit(log("ip", f"ipwho.is ← {ip}"))
        d = await net.get_json(f"https://ipwho.is/{ip}", {"lang": "fr"}, retries=2)
        if not d.get("success", True):
            await emit(log("ip", f"ipwho.is : {d.get('message')}", "warn"))
            return
        conn = d.get("connection") or {}
        lat, lon = d.get("latitude"), d.get("longitude")
        pivots = [pivot("domain", conn["domain"])] if conn.get("domain") else []
        await emit(
            card(
                "ip",
                "Géolocalisation IP (ipwho.is)",
                f"{ip} · {d.get('city') or ''} {(d.get('flag') or {}).get('emoji', '')}",
                subtitle=f"{d.get('region') or ''}, {d.get('country') or ''}",
                fields=[
                    ("Type", d.get("type")),
                    ("Pays", f"{d.get('country')} ({d.get('country_code')})"),
                    ("Région", d.get("region")),
                    ("Ville", d.get("city")),
                    ("Code postal", d.get("postal")),
                    ("ASN", f"AS{conn.get('asn')}" if conn.get("asn") else None),
                    ("Organisation", conn.get("org")),
                    ("FAI", conn.get("isp")),
                    ("Fuseau", (d.get("timezone") or {}).get("id")),
                ],
                geo={"lat": lat, "lon": lon, "label": ip} if lat and lon else None,
                links=[
                    link("Plans", f"https://maps.apple.com/?ll={lat},{lon}&q={ip}"),
                    link("Shodan", f"https://www.shodan.io/host/{ip}"),
                    link("AbuseIPDB", f"https://www.abuseipdb.com/check/{ip}"),
                    link("GreyNoise", f"https://viz.greynoise.io/ip/{ip}"),
                    link("BGP (bgp.tools)", f"https://bgp.tools/prefix/{ip}"),
                ],
                pivots=pivots,
                text="Géolocalisation IP approximative (ville du FAI, rarement l'adresse réelle).",
            )
        )

    async def rdap():
        await emit(log("ip", f"RDAP ← {ip}"))
        try:
            d = await net.get_json(f"{RDAP_RIPE}/ip/{ip}", retries=1)
        except net.SourceError:
            d = await net.get_json(f"{RDAP_ANY}/ip/{ip}", retries=1)
        items = []
        for ent in d.get("entities") or []:
            v = _vcard(ent)
            desc = " · ".join(x for x in (v.get("fn"), v.get("adr"), v.get("email")) if x)
            if desc:
                items.append({"label": ", ".join(ent.get("roles") or []) or ent.get("handle", ""), "value": desc})
        await emit(
            card(
                "ip",
                "RDAP (RIPE NCC / RIR)",
                d.get("name") or d.get("handle") or ip,
                subtitle=f"{d.get('startAddress', '')} – {d.get('endAddress', '')}",
                fields=[("Pays", d.get("country")), ("Type", d.get("type")), ("Handle", d.get("handle"))],
                items=items[:8] or None,
            )
        )

    async def ptr():
        d = await net.get_json(DOH, {"name": _ptr_name(ip), "type": "PTR"}, retries=1, timeout=8)
        names = [a.get("data", "").rstrip(".") for a in d.get("Answer") or [] if a.get("type") == 12]
        if names:
            await emit(log("ip", f"PTR → {', '.join(names)}", "ok"))
            await emit(card("ip", "DNS inverse (PTR)", names[0], pivots=[pivot("domain", n) for n in names]))
        else:
            await emit(log("ip", "PTR → aucun nom inverse", "warn"))

    for r in await asyncio.gather(geo(), rdap(), ptr(), return_exceptions=True):
        if isinstance(r, Exception):
            await emit(log("ip", f"{type(r).__name__}: {r}", "err"))
    await emit(dorks.for_ip(ip))
