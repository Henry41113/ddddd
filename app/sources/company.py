"""Entreprises & dirigeants : API Recherche d'entreprises (INSEE SIRENE + RNE) et BODACC."""
from __future__ import annotations

import json
from typing import Any

from .. import net
from ..events import Emit, card, link, log, pivot

RE_API = "https://recherche-entreprises.api.gouv.fr"
BODACC_API = (
    "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/"
    "annonces-commerciales/records"
)
SRC = "Recherche d'entreprises (INSEE SIRENE / RNE)"
SRC_BODACC = "BODACC (annonces légales)"

NATURE_JURIDIQUE = {
    "1000": "Entrepreneur individuel",
    "5202": "SNC",
    "5306": "SCS",
    "5370": "Société de participations financières",
    "5410": "SARL nationale",
    "5498": "EURL",
    "5499": "SARL",
    "5505": "SA à participation ouvrière",
    "5510": "SA à conseil d'administration",
    "5599": "SA à conseil d'administration",
    "5699": "SA à directoire",
    "5710": "SAS",
    "5720": "SASU",
    "5785": "Société d'exercice libéral par actions simplifiée",
    "6316": "CUMA",
    "6533": "GAEC",
    "6540": "SCI",
    "6599": "Société civile",
    "7210": "Commune",
    "7220": "Département",
    "7229": "Collectivité territoriale",
    "7389": "Établissement public national administratif",
    "8110": "Régime général de la Sécurité sociale",
    "9210": "Association non déclarée",
    "9220": "Association déclarée",
    "9221": "Association déclarée d'insertion",
    "9230": "Association reconnue d'utilité publique",
    "9300": "Fondation",
}

EFFECTIFS = {
    "NN": "non employeur",
    "00": "0 salarié",
    "01": "1-2",
    "02": "3-5",
    "03": "6-9",
    "11": "10-19",
    "12": "20-49",
    "21": "50-99",
    "22": "100-199",
    "31": "200-249",
    "32": "250-499",
    "41": "500-999",
    "42": "1 000-1 999",
    "51": "2 000-4 999",
    "52": "5 000-9 999",
    "53": "10 000+",
}


def _euros(v: Any) -> str | None:
    try:
        return f"{int(v):,} €".replace(",", " ")
    except (TypeError, ValueError):
        return None


def _dirigeant_name(d: dict) -> str:
    if d.get("type_dirigeant") == "personne morale":
        return d.get("denomination") or d.get("siren") or "?"
    prenoms = (d.get("prenoms") or "").split(" ")[0].title()
    nom = (d.get("nom") or "").split(" (")[0].title()
    return f"{prenoms} {nom}".strip()


def company_card(r: dict, module: str = "company") -> dict:
    siren = r.get("siren", "")
    siege = r.get("siege") or {}
    actif = r.get("etat_administratif") == "A"
    fin = r.get("finances") or {}
    last_year = max(fin.keys()) if fin else None
    nj = r.get("nature_juridique")

    dirigeants = r.get("dirigeants") or []
    items = []
    pivots = []
    for d in dirigeants[:15]:
        name = _dirigeant_name(d)
        extra = []
        if d.get("qualite"):
            extra.append(d["qualite"])
        if d.get("annee_de_naissance"):
            extra.append(f"né(e) en {d['annee_de_naissance']}")
        items.append({"label": name, "value": " · ".join(extra)})
        if d.get("type_dirigeant") == "personne physique" and name:
            pivots.append(pivot("person", name, f"👤 {name}"))
        elif d.get("siren"):
            pivots.append(pivot("siren", d["siren"], f"🏢 {name}"))

    geo = None
    if siege.get("latitude") and siege.get("longitude"):
        try:
            geo = {"lat": float(siege["latitude"]), "lon": float(siege["longitude"]), "label": siege.get("adresse")}
        except ValueError:
            geo = None
    if siege.get("adresse"):
        pivots.append(pivot("address", siege["adresse"], "📍 Adresse du siège"))

    tags = ["ACTIVE" if actif else "FERMÉE"]
    comp = r.get("complements") or {}
    for key, label in (
        ("est_association", "ASSOCIATION"),
        ("est_entrepreneur_individuel", "EI"),
        ("est_ess", "ESS"),
        ("est_service_public", "SERVICE PUBLIC"),
        ("est_qualiopi", "QUALIOPI"),
        ("est_rge", "RGE"),
    ):
        if comp.get(key):
            tags.append(label)
    if r.get("categorie_entreprise"):
        tags.append(r["categorie_entreprise"])

    fields = [
        ("SIREN", siren),
        ("SIRET siège", siege.get("siret")),
        ("Forme", NATURE_JURIDIQUE.get(nj or "", nj)),
        ("Activité (NAF)", r.get("activite_principale")),
        ("Création", r.get("date_creation")),
        ("Fermeture", r.get("date_fermeture")),
        ("Siège", siege.get("adresse")),
        ("Nom commercial", siege.get("nom_commercial")),
        ("Enseignes", siege.get("liste_enseignes")),
        ("Effectif", EFFECTIFS.get(r.get("tranche_effectif_salarie") or "", r.get("tranche_effectif_salarie"))),
        ("Établissements", f"{r.get('nombre_etablissements_ouverts', '?')} ouverts / {r.get('nombre_etablissements', '?')}"),
        ("TVA intracom.", r.get("tva")),
    ]
    if last_year:
        fields.append((f"CA {last_year}", _euros(fin[last_year].get("ca"))))
        fields.append((f"Résultat {last_year}", _euros(fin[last_year].get("resultat_net"))))
    if comp.get("identifiant_association"):
        fields.append(("RNA", comp["identifiant_association"]))

    links = [
        link("Annuaire Entreprises", f"https://annuaire-entreprises.data.gouv.fr/entreprise/{siren}"),
        link("Pappers", f"https://www.pappers.fr/entreprise/{siren}"),
        link("Societe.com", f"https://www.societe.com/cgi-bin/search?champs={siren}"),
        link("BODACC", f"https://www.bodacc.fr/pages/annonces-commerciales/?q.registre={siren}"),
        link("Infogreffe", f"https://www.infogreffe.fr/recherche-entreprise-dirigeants/resultats-entreprise-dirigeants?phrase={siren}"),
    ]
    if geo:
        links.append(link("Plans", f"https://maps.apple.com/?ll={geo['lat']},{geo['lon']}&q={siren}"))

    return card(
        module,
        SRC,
        r.get("nom_complet") or siren,
        subtitle=f"SIREN {siren}" + (f" · {r.get('sigle')}" if r.get("sigle") else ""),
        fields=fields,
        links=links,
        pivots=pivots,
        tags=tags,
        geo=geo,
        items=items or None,
        level="ok" if actif else "warn",
    )


def _zone_params(opts: dict) -> dict:
    p: dict[str, Any] = {}
    dep = (opts.get("dep") or "").strip().upper()
    if dep:
        p["departement"] = dep
    return p


async def search_company(query: str, opts: dict, emit: Emit, limit: int = 8) -> list[dict]:
    await emit(log("company", f"SIRENE ← « {query} »"))
    params = {"q": query, "per_page": limit, "page": 1, **_zone_params(opts)}
    data = await net.get_json(f"{RE_API}/search", params, retries=4)
    results = data.get("results") or []
    total = data.get("total_results", len(results))
    await emit(log("company", f"SIRENE → {total} résultat(s)", "ok" if total else "warn"))
    if not results:
        await emit(card("company", SRC, "Aucune entreprise trouvée", text=f"Requête : {query}", level="dim"))
    for r in results:
        await emit(company_card(r))
    if total > len(results):
        await emit(
            card(
                "company",
                SRC,
                f"{total - len(results)} autre(s) résultat(s)",
                links=[link("Voir tout sur Annuaire Entreprises", f"https://annuaire-entreprises.data.gouv.fr/rechercher?terme={query}")],
                level="dim",
            )
        )
    return results


async def lookup_siren(value: str, opts: dict, emit: Emit) -> dict | None:
    siren = value[:9]
    await emit(log("company", f"SIRENE ← SIREN {siren}" + (f" (SIRET {value})" if len(value) == 14 else "")))
    data = await net.get_json(f"{RE_API}/search", {"q": siren, "per_page": 1}, retries=4)
    results = [r for r in data.get("results") or [] if r.get("siren") == siren]
    if not results:
        await emit(card("company", SRC, f"SIREN {siren} introuvable", text="Entreprise non diffusible, radiée ancienne ou numéro invalide.", level="warn"))
        return None
    r = results[0]
    await emit(company_card(r))
    if len(value) == 14:
        etab = next((e for e in r.get("matching_etablissements") or [] if e.get("siret") == value), None)
        if etab:
            await emit(
                card(
                    "company",
                    SRC,
                    f"Établissement {value}",
                    fields=[
                        ("Adresse", etab.get("adresse")),
                        ("Siège", "oui" if etab.get("est_siege") else "non"),
                        ("État", "actif" if etab.get("etat_administratif") == "A" else "fermé"),
                        ("Création", etab.get("date_creation")),
                        ("NAF", etab.get("activite_principale")),
                    ],
                    pivots=[pivot("address", etab["adresse"], "📍 Adresse")] if etab.get("adresse") else None,
                )
            )
    await bodacc_for_siren(siren, emit)
    return r


async def search_person(name: str, opts: dict, emit: Emit) -> None:
    """Mandats sociaux d'une personne (registre national des entreprises)."""
    parts = name.split()
    # Heuristique FR : "Prénom Nom" ou "NOM Prénom" (NOM en majuscules)
    upper = [p for p in parts if p.isupper() and len(p) > 1]
    if upper and len(upper) < len(parts):
        nom = " ".join(upper)
        prenoms = " ".join(p for p in parts if p not in upper)
    else:
        prenoms, nom = parts[0], " ".join(parts[1:])
    await emit(log("person", f"RNE ← dirigeant nom={nom} prénom={prenoms}"))
    params = {
        "nom_personne": nom,
        "prenoms_personne": prenoms,
        "per_page": 10,
        **_zone_params(opts),
    }
    data = await net.get_json(f"{RE_API}/search", params, retries=4)
    results = data.get("results") or []
    total = data.get("total_results", len(results))
    await emit(log("person", f"RNE → {total} société(s) liée(s)", "ok" if total else "warn"))
    if not results:
        await emit(card("person", SRC, f"Aucun mandat trouvé pour {name}", text="Essaie l'ordre inverse (Nom Prénom) ou sans accent.", level="dim"))
        return

    # synthèse des mandats
    rows = []
    births = set()
    for r in results:
        for d in r.get("dirigeants") or []:
            if (d.get("nom") or "").upper().startswith(nom.upper()) and prenoms.upper().split(" ")[0] in (d.get("prenoms") or "").upper():
                rows.append(
                    {
                        "label": r.get("nom_complet") or r["siren"],
                        "value": f"{d.get('qualite') or '?'} · SIREN {r['siren']}" + ("" if r.get("etat_administratif") == "A" else " · fermée"),
                        "pivot": pivot("siren", r["siren"]),
                    }
                )
                if d.get("date_de_naissance"):
                    births.add(d["date_de_naissance"])
    await emit(
        card(
            "person",
            SRC,
            f"Mandats de {name}",
            subtitle=f"{total} société(s) · homonymes possibles",
            fields=[("Naissance (mois)", sorted(births) if births else None)],
            items=rows[:25] or None,
            level="ok",
        )
    )
    for r in results[:5]:
        await emit(company_card(r, module="person"))


async def near_point(lat: float, lon: float, emit: Emit, radius_km: float = 0.05) -> None:
    await emit(log("address", f"SIRENE ← entreprises dans un rayon de {int(radius_km * 1000)} m"))
    params = {"lat": lat, "long": lon, "radius": radius_km, "per_page": 15}
    data = await net.get_json(f"{RE_API}/near_point", params, retries=4)
    results = data.get("results") or []
    await emit(log("address", f"SIRENE → {data.get('total_results', len(results))} entreprise(s) à proximité"))
    if not results:
        return
    items = []
    for r in results:
        etab = (r.get("matching_etablissements") or [{}])[0]
        items.append(
            {
                "label": r.get("nom_complet") or r["siren"],
                "value": f"{etab.get('adresse') or ''} · NAF {r.get('activite_principale') or '?'}"
                + ("" if r.get("etat_administratif") == "A" else " · fermée"),
                "pivot": pivot("siren", r["siren"]),
            }
        )
    await emit(card("address", SRC, f"Entreprises à ≤ {int(radius_km * 1000)} m", items=items))


def _parse_json_field(v: Any) -> Any:
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _bodacc_item(r: dict) -> dict:
    desc = ""
    for key in ("jugement", "acte", "modificationsgenerales", "radiationaurcs", "depot"):
        val = _parse_json_field(r.get(key))
        if isinstance(val, dict):
            desc = val.get("complementJugement") or val.get("nature") or val.get("descriptif") or val.get("dateCloture") or ""
            if isinstance(desc, dict):
                desc = ""
            if desc:
                break
    label = f"{r.get('dateparution', '')} · {r.get('familleavis_lib') or r.get('familleavis') or ''}"
    value = f"{r.get('commercant') or ''} — {r.get('ville') or ''}"
    if desc:
        value += f" — {str(desc)[:180]}"
    item = {"label": label, "value": value}
    if r.get("url_complete"):
        item["links"] = [link("Annonce", r["url_complete"])]
    return item


async def bodacc_for_siren(siren: str, emit: Emit) -> None:
    await emit(log("bodacc", f"BODACC ← registre {siren}"))
    params = {
        "limit": 12,
        "refine": f"registre:{siren}",
        "order_by": "dateparution desc",
    }
    try:
        data = await net.get_json(BODACC_API, params, retries=2, timeout=30)
    except net.SourceError as e:
        await emit(log("bodacc", f"BODACC indisponible ({e})", "err"))
        return
    results = data.get("results") or []
    total = data.get("total_count", len(results))
    await emit(log("bodacc", f"BODACC → {total} annonce(s)", "ok" if total else "warn"))
    if not results:
        return
    procedures = [r for r in results if (r.get("familleavis") or "") in ("collective", "radiation")]
    await emit(
        card(
            "bodacc",
            SRC_BODACC,
            f"{total} annonce(s) légale(s)",
            subtitle="Ventes, modifications, dépôts de comptes, procédures collectives",
            items=[_bodacc_item(r) for r in results],
            tags=["PROCÉDURE / RADIATION"] if procedures else None,
            level="warn" if procedures else "info",
            links=[link("Tout voir sur bodacc.fr", f"https://www.bodacc.fr/pages/annonces-commerciales/?q.registre={siren}")],
        )
    )


async def bodacc_fulltext(query: str, emit: Emit, module: str = "bodacc") -> None:
    await emit(log(module, f"BODACC ← plein texte « {query} »"))
    safe = query.replace('"', " ")
    params = {"limit": 8, "where": f'search("{safe}")', "order_by": "dateparution desc"}
    try:
        data = await net.get_json(BODACC_API, params, retries=2, timeout=30)
    except net.SourceError as e:
        await emit(log(module, f"BODACC indisponible ({e})", "err"))
        return
    results = data.get("results") or []
    total = data.get("total_count", len(results))
    await emit(log(module, f"BODACC → {total} annonce(s)", "ok" if total else "warn"))
    if results:
        await emit(
            card(
                module,
                SRC_BODACC,
                f"BODACC : {total} annonce(s) mentionnant « {query} »",
                items=[_bodacc_item(r) for r in results],
                level="info",
            )
        )
