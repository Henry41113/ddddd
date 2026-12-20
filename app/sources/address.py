"""Adresses : Géoplateforme IGN (BAN), découpage administratif, cadastre, entreprises à proximité."""
from __future__ import annotations

import asyncio
import json

from .. import net
from ..events import Emit, card, link, log, pivot
from . import company, dorks

GEOCODE = "https://data.geopf.fr/geocodage/search"
GEO_API = "https://geo.api.gouv.fr"
CADASTRE = "https://apicarto.ign.fr/api/cadastre/parcelle"


def map_links(lat: float, lon: float, label: str = "") -> list[dict]:
    return [
        link("Plans (Apple)", f"https://maps.apple.com/?ll={lat},{lon}&q={label or 'cible'}"),
        link("Google Maps", f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"),
        link("Street View", f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat},{lon}"),
        link(
            "Géoportail (photo aérienne)",
            f"https://www.geoportail.gouv.fr/carte?c={lon},{lat}&z=19&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes",
        ),
        link("Ventes immobilières (DVF)", f"https://explore.data.gouv.fr/fr/immobilier?onglet=carte&filtre=tous&lat={lat}&lng={lon}&zoom=18"),
        link("OpenStreetMap", f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=19/{lat}/{lon}"),
    ]


async def commune_card(citycode: str, emit: Emit) -> None:
    try:
        c = await net.get_json(
            f"{GEO_API}/communes/{citycode}",
            {"fields": "nom,code,codesPostaux,population,departement,region,surface,epci"},
            retries=4,
            ok_404=True,
        )
    except net.SourceError as e:
        await emit(log("address", f"geo.api.gouv.fr indisponible ({e})", "warn"))
        return
    if not c:
        return
    surface = c.get("surface")
    await emit(
        card(
            "address",
            "Découpage administratif (geo.api.gouv.fr)",
            f"Commune : {c.get('nom')}",
            subtitle=f"INSEE {c.get('code')}",
            fields=[
                ("Codes postaux", c.get("codesPostaux")),
                ("Population", f"{c['population']:,}".replace(",", " ") if c.get("population") else None),
                ("Superficie", f"{surface / 100:.1f} km²" if surface else None),
                ("Département", f"{c['departement']['nom']} ({c['departement']['code']})" if c.get("departement") else None),
                ("Région", (c.get("region") or {}).get("nom")),
                ("Intercommunalité", (c.get("epci") or {}).get("nom")),
            ],
            links=[link("Fiche INSEE", f"https://www.insee.fr/fr/statistiques/zones/1405599?geo=COM-{c.get('code')}")],
            level="dim",
        )
    )


async def cadastre_card(lat: float, lon: float, emit: Emit) -> None:
    geom = json.dumps({"type": "Point", "coordinates": [lon, lat]})
    try:
        data = await net.get_json(CADASTRE, {"geom": geom}, retries=1, timeout=12)
    except net.SourceError as e:
        await emit(log("address", f"Cadastre (API Carto) indisponible ({e})", "warn"))
        return
    feats = (data or {}).get("features") or []
    if not feats:
        await emit(log("address", "Cadastre → aucune parcelle au point exact", "warn"))
        return
    p = feats[0].get("properties") or {}
    idu = p.get("idu") or ""
    await emit(
        card(
            "address",
            "Cadastre (IGN API Carto)",
            f"Parcelle {p.get('section', '')} {p.get('numero', '')}",
            subtitle=p.get("nom_com"),
            fields=[
                ("Identifiant", idu),
                ("Section / n°", f"{p.get('section')} {p.get('numero')}"),
                ("Contenance", f"{p['contenance']} m²" if p.get("contenance") else None),
                ("Commune (INSEE)", f"{p.get('code_dep', '')}{p.get('code_com', '')}"),
            ],
            links=[link("Voir la parcelle", f"https://cadastre.data.gouv.fr/map?style=ortho&parcelleId={idu}")] if idu else None,
        )
    )


async def run(query: str, opts: dict, emit: Emit) -> None:
    await emit(log("address", f"BAN/IGN ← « {query} »"))
    data = await net.get_json(GEOCODE, {"q": query, "limit": 8}, retries=3)
    feats = data.get("features") or []
    dep = (opts.get("dep") or "").strip().upper()
    if dep:
        in_zone = [f for f in feats if (f.get("properties") or {}).get("depcode", "").upper() == dep]
        feats = in_zone or feats
    if not feats:
        await emit(card("address", "Base Adresse Nationale (IGN)", "Adresse introuvable", text=query, level="warn"))
        return
    best = feats[0]
    p = best["properties"]
    lon, lat = best["geometry"]["coordinates"]
    score = p.get("score") or 0
    await emit(log("address", f"BAN → {p.get('label')} (score {score:.2f})", "ok" if score > 0.6 else "warn"))
    alternatives = [
        {"label": f["properties"].get("label"), "value": f"score {f['properties'].get('score', 0):.2f}", "pivot": pivot("address", f["properties"].get("label"))}
        for f in feats[1:5]
    ]
    await emit(
        card(
            "address",
            "Base Adresse Nationale (IGN Géoplateforme)",
            p.get("label") or query,
            subtitle=p.get("context"),
            fields=[
                ("Type", p.get("type")),
                ("Score", f"{score:.2f}"),
                ("Code postal", p.get("postcode")),
                ("Commune (INSEE)", f"{p.get('city')} ({p.get('citycode')})"),
                ("GPS", f"{lat:.6f}, {lon:.6f}"),
                ("Identifiant BAN", p.get("banId") or p.get("id")),
            ],
            geo={"lat": lat, "lon": lon, "label": p.get("label")},
            links=map_links(lat, lon, p.get("label") or ""),
            items=alternatives or None,
            level="ok" if score > 0.6 else "warn",
        )
    )

    tasks = [commune_card(p["citycode"], emit)] if p.get("citycode") else []
    tasks.append(cadastre_card(lat, lon, emit))
    tasks.append(company.near_point(lat, lon, emit))
    for res in await asyncio.gather(*tasks, return_exceptions=True):
        if isinstance(res, Exception):
            await emit(log("address", f"{type(res).__name__}: {res}", "err"))
    if p.get("type") in ("housenumber", "street"):
        dk = dorks.for_address(p.get("name") or "", p.get("city") or "", p.get("postcode") or "")
        if dk:
            await emit(dk)
