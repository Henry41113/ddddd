# OSINT//FR — console OSINT multi-sources pour iPhone (zone France)

Interface sobre et professionnelle (thème sombre, couleur d'accent au choix), pensée d'abord pour l'iPhone (PWA plein écran), qui interroge
en parallèle de nombreuses sources ouvertes à partir d'**une seule saisie** : le type de cible est
détecté automatiquement, les résultats arrivent en direct et chaque valeur trouvée est un **pivot**
cliquable qui relance une recherche.

Moteur principal : **[soxoj/maigret](https://github.com/soxoj/maigret)** (plus de 3 000 sites, dont environ
340 sites français), cloné dans `vendor/maigret` (sous-module Git).

## Mémoire du projet (reprise de session)

| | |
|---|---|
| Point de reprise détaillé | [`ETAT.md`](ETAT.md) : fait, reste à faire, mémo technique |
| Consignes pour Claude | [`CLAUDE.md`](CLAUDE.md) : français, iPhone uniquement, plans en cases à cocher, maquettes en images |
| Branche de travail | `claude/osint-multi-source-iphone-5h1ebe` (déploiement Vercel automatique) |
| Production | https://ddddd-brice-f396.vercel.app (projet Vercel `ddddd`, équipe brice) |
| Version actuelle | v3 « pro sobre » (commit 7113154), cache service worker `osintfr-v5` |

**À faire ensuite, dans l'ordre :**
1. Faire ignorer la branche `gh-pages` par Vercel : elle échoue à chaque push (`FASTAPI_ENTRYPOINT_NOT_FOUND`), sans effet sur la prod.
2. Dorks « identité française » (détail dans `ETAT.md`), avec la parité Python/JS testée.
3. Migrer vers le nouveau dépôt `osint`, une fois l'application Claude GitHub autorisée dessus, puis rebrancher Vercel.

| Accueil | Entreprise (SIREN) | Pivot → dirigeant | Téléphone |
|---|---|---|---|
| ![](docs/screenshot-accueil.png) | ![](docs/screenshot-entreprise.png) | ![](docs/screenshot-personne.png) | ![](docs/screenshot-telephone.png) |

## Utiliser sans PC

### Mode autonome : ouvre et c'est prêt

**https://henry41113.github.io/ddddd/**

Ouvre ce lien dans Safari sur l'iPhone, puis Partager → **Sur l'écran d'accueil**. Tout tourne dans le
téléphone : aucun serveur, aucun compte, aucun jeton. L'appli interroge directement les API publiques
françaises.

| Module | Mode autonome | Mode complet (serveur) |
|---|---|---|
| Entreprise, SIREN, dirigeant, BODACC | ✔ | ✔ |
| Adresse (BAN, commune, cadastre, entreprises voisines) | ✔ | ✔ |
| Domaine (RDAP, DNS, sous-domaines), IP | ✔ | ✔ |
| Téléphone | ✔ (sans l'opérateur d'origine) | ✔ |
| E-mail : fournisseur, MX, Gravatar | ✔ | ✔ |
| E-mail : inscriptions sur plus de 110 sites (holehe) | — | ✔ |
| Pseudo | vérification directe sur 11 services + liens vers 175 sites | maigret : plus de 3 000 sites |

La page est republiée automatiquement par GitHub Actions (`.github/workflows/pages.yml`) à chaque
modification de l'interface.

### Autre hébergement du mode autonome : Vercel

`vercel.json` est fourni : importe le dépôt sur vercel.com (New Project) et valide, sans réglage.

### Mode complet hébergé : un clic sur Render

[![Déployer sur Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Henry41113/ddddd)

Connecte-toi à Render avec GitHub, puis valide : `render.yaml` crée le service Docker (formule gratuite,
région Francfort). Le **jeton d'accès** est généré automatiquement ; tu le trouves dans Render, rubrique
osint-fr → Environment → `OSINT_TOKEN`. La formule gratuite met le service en veille après 15 minutes
d'inactivité : la première ouverture prend alors environ une minute.

Plan de développement (cases à cocher) : [ROADMAP.md](ROADMAP.md).

## Ce que ça cherche

| Saisie (détection auto) | Sources interrogées |
|---|---|
| **Pseudo** `jdupont59` | maigret : environ 340 sites FR + top 500 mondial par défaut, jusqu'à 15 000 sites. Profils trouvés en direct, données extraites (nom, lieu, liens) |
| **E-mail** `x@orange.fr` | holehe (plus de 110 sites, sans les modules qui envoient un mail de réinitialisation), Gravatar, MX, fournisseur (Orange, Free, SFR, La Poste…), adresse jetable |
| **Téléphone** `06 12 34 56 78` | libphonenumber : type, opérateur d'origine, zone (01 à 05), numéros 08 surtaxés, **plages de démarchage ARCEP** (0162, 0163, 0270…), liens annuaire inversé et avis spam |
| **SIREN / SIRET** `424 761 419` | API Recherche d'entreprises (INSEE SIRENE + RNE) : identité, siège, dirigeants, finances, effectifs, TVA. Plus les annonces **BODACC** |
| **Entreprise** `Boulangerie Paul` | SIRENE plein texte (filtrable par département) |
| **Personne** `Prénom Nom` | Mandats de dirigeant (RNE) avec mois de naissance, mentions BODACC |
| **Adresse** `8 bd du Port Amiens` | BAN / Géoplateforme IGN, commune (geo.api.gouv.fr), parcelle cadastrale, **entreprises à moins de 50 m**, liens Plans, Street View, Géoportail, ventes immobilières (DVF) |
| **Domaine** `exemple.fr` | RDAP AFNIC (.fr) ou rdap.org, DNS complet (MX, SPF, DMARC, TXT), sous-domaines via crt.sh |
| **IP** | Géolocalisation et ASN (ipwho.is), RDAP RIPE, DNS inverse |

Pour chaque type, des **dorks** Google, Bing et DuckDuckGo localisés France sont aussi générés
(LinkedIn FR, Pappers, Societe.com, presse régionale, Leboncoin, PDF…).

Côté interface :

- **Piste d'enquête** : fil d'Ariane des pivots ; on revient en arrière instantanément, les résultats restent en cache.
- **Dossier** : épingle des cartes (📌) puis exporte en Markdown ou JSON, ou partage avec la feuille de partage iOS.
- **Historique** local, réglages (zone / département, périmètre maigret, délai), écran maintenu allumé pendant les longs scans.
- Thème CRT : pluie matricielle (économe en batterie), lignes de balayage, effet glitch. Tout est désactivable.

## Installation sur ta machine (PC, Mac, Raspberry Pi, VPS)

Le serveur tourne sur une machine ; l'iPhone l'ouvre dans Safari.

### Option A : Docker (recommandé)

```bash
git clone --recurse-submodules <url-de-ce-dépôt> osint-fr && cd osint-fr
docker compose up -d --build
docker compose logs osint        # affiche le jeton et le QR code
```

### Option B : Python 3.10+

```bash
git clone --recurse-submodules <url-de-ce-dépôt> osint-fr && cd osint-fr
./install.sh      # Windows : install.bat
./run.sh          # Windows : run.bat
```

Au démarrage, le terminal affiche l'adresse locale, le **jeton d'accès** et un **QR code**.

## Ouvrir depuis l'iPhone

1. **Même Wi-Fi** (le plus simple) : scanne le QR code avec l'appareil photo, ou ouvre
   `http://IP-DU-PC:8000` puis colle le jeton. Avec Docker, définis
   `OSINT_PUBLIC_URL=http://192.168.x.x:8000` pour que le QR code pointe vers la bonne adresse.
2. **En 4G / 5G, de partout** :
   - **Tailscale** (privé, gratuit) : installe-le sur le PC et sur l'iPhone, puis ouvre
     `http://nom-du-pc:8000`. Pour du HTTPS : `tailscale serve 8000`.
   - **Cloudflare Tunnel** : `cloudflared tunnel --url http://localhost:8000` donne une URL `https://…`.
     L'accès reste protégé par le jeton.
3. **Installer comme une app** : dans Safari, Partager → **Sur l'écran d'accueil**. L'appli s'ouvre
   en plein écran, sans barre Safari. En HTTPS, la coque se charge instantanément grâce au service worker.

## Configuration (variables d'environnement)

| Variable | Défaut | Rôle |
|---|---|---|
| `OSINT_TOKEN` | généré dans `data/token.txt` | Jeton d'accès (`off` désactive l'authentification, à réserver à un usage strictement local) |
| `OSINT_PORT` | `8000` | Port d'écoute |
| `OSINT_PUBLIC_URL` | — | Adresse affichée dans le QR code |
| `OSINT_MAIGRET_PROXY` | — | Proxy pour maigret, ex. `socks5://127.0.0.1:9050` (Tor) |
| `OSINT_MAIGRET_CONNECTIONS` | `60` | Connexions simultanées de maigret |
| `OSINT_HTTP_TIMEOUT` | `15` | Délai des API publiques (s) |
| `OSINT_LOW_MEMORY` | — | `1` sur un hébergement à 512 Mo : retire le périmètre « tous les sites » |

## Architecture

```
app/
  main.py          FastAPI : authentification par jeton (cookie HttpOnly), flux SSE /api/search, en-têtes CSP
  search.py        orchestrateur : détection du type, modules lancés en parallèle
  detect.py        détection : e-mail, tél FR, SIREN/SIRET, IP, domaine, adresse, nom, pseudo
  sources/         username (maigret) · email (holehe) · phone · company (SIRENE/RNE/BODACC)
                   address (BAN/IGN/cadastre) · domain (RDAP/DNS/crt.sh/IP) · dorks
  static/          PWA sans dépendance : index.html, app.css, app.js, sw.js, manifest
                   engine.js : moteur autonome (mêmes modules, exécutés dans le navigateur)
scripts/           build_pages.sh (site autonome) · gen_sites.py (liste de sites depuis maigret)
vendor/maigret     sous-module soxoj/maigret
tests/             pytest hors ligne (détection, téléphone, maigret sur un faux site local, API)
```

Toutes les sources sont gratuites et **sans clé d'API**. Mettre à jour la base de sites de maigret :
`git submodule update --remote vendor/maigret && ./install.sh`.

Tests : `pip install -r requirements-dev.txt && pytest -q`.

## Cadre légal

Outil destiné à la recherche en sources ouvertes légitime : vérification d'entreprises, due diligence,
lutte contre la fraude et les arnaques, sécurité de ses propres actifs, journalisme, enquêtes autorisées.
Les données personnelles restent soumises au **RGPD** et à la loi Informatique et Libertés. La collecte
déloyale de données (art. 226-18 du Code pénal) et le harcèlement sont des délits. Tu es responsable de
l'usage que tu en fais.

Licences : maigret (MIT), holehe (GPLv3), données publiques sous Licence Ouverte (Etalab).
