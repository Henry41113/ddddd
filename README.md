# GTA VI · Stats en direct (PS5)

Tableau de bord qui affiche **en temps réel** tes statistiques de *Grand Theft Auto VI* sur PS5, en réunissant toutes les sources de données qu'on peut atteindre depuis l'extérieur de la console.

![Aperçu du tableau de bord en mode démo](docs/apercu-demo.png)

## Ce qu'il faut savoir d'abord

GTA VI est sorti le 19 novembre 2026 en **solo uniquement**. Rockstar ne publie **aucune API de statistiques** pour ce jeu : le Social Club ne couvre que GTA V / GTA Online, et le jeu n'a pas de mode en ligne. Les chiffres détaillés (argent gagné, % d'histoire, véhicules volés…) n'existent que dans le menu **PAUSE → PROGRESSION → STATS**.

Ce projet combine donc plusieurs sources indirectes, de la plus simple à la plus poussée :

| # | Source | Ce qu'elle donne | Fréquence | Ce qu'il te faut |
|---|--------|------------------|-----------|------------------|
| 1 | **Présence PSN** | en ligne / en jeu, détection automatique du début et de la fin des sessions, statut riche affiché par le jeu | ~15 s | le jeton NPSSO |
| 2 | **Temps de jeu PSN** | temps total, nombre de lancements, première et dernière partie (compteur extrapolé à la seconde pendant la session) | ~2 min | NPSSO |
| 3 | **Trophées PSN** | les 55 trophées, dates, rareté, **compteurs de progression suivis par la PS5** (véhicules découverts /100, cascades /250, $ dépensés /100 000, $ blanchis /250 000…), chapitres d'histoire terminés | ~45 s en jeu | NPSSO |
| 4 | **Activités PS5** (GraphQL de l'app PlayStation) | progression des missions **si** le jeu expose des cartes d'activité | ~2 min | NPSSO avec `duid` (obtenu automatiquement) |
| 5 | **Captures cloud PS5** | récupère tes captures GTA VI envoyées automatiquement ; une capture du menu Stats est **lue par OCR** | ~1 min | envoi automatique activé sur la PS5 |
| 6 | **Agent vision** (OCR du HUD) | **argent, niveau de recherche (6 étoiles), santé, armure** plusieurs fois par seconde, et lecture du menu Stats dès que tu l'ouvres | 3 lectures/s | Remote Play (chiaki-py), une carte d'acquisition HDMI ou une capture d'écran du PC |
| 7 | **Saisie manuelle** | n'importe quelle valeur du menu Stats, depuis le tableau de bord | — | rien |

Ce qui n'est **pas** possible, et volontairement absent : lire la mémoire du jeu ou les sauvegardes (chiffrées sur PS5 ; il faudrait une console piratée), ou toute modification du jeu.

## Installation

Prérequis : **Node.js 22+**. Pour l'agent vision : **Python 3.10+**.

```bash
npm install
npm run demo        # interface avec des données simulées → http://localhost:8686
```

### Brancher ton compte PSN

1. Connecte-toi sur <https://www.playstation.com> dans ton navigateur.
2. Ouvre <https://ca.account.sony.com/api/v1/ssocookie> et copie la valeur `npsso` (64 caractères).
3. `cp .env.example .env`, puis colle-la dans `PSN_NPSSO=`.
4. `npm run check` teste chaque source une par une (connexion, présence, temps de jeu, trophées, Activités, captures).
5. `npm start`

> Le NPSSO équivaut à un mot de passe : il reste sur ta machine (`.env` et `data/` sont ignorés par git). Il expire au bout d'environ 2 mois : il suffit alors d'en coller un nouveau.

## Sans ordinateur : tout depuis l'iPhone

Le serveur tourne gratuitement chez **Render.com**, et ton iPhone l'ouvre comme une app. Compte environ 10 minutes, tout se fait dans Safari.

**1. Récupère ton jeton NPSSO (Safari, sur l'iPhone)**
1. Ouvre <https://www.playstation.com>, puis connecte-toi avec ton compte PSN.
2. Dans le même Safari, ouvre <https://ca.account.sony.com/api/v1/ssocookie>.
3. La page affiche `{"npsso":"…"}`. Copie les 64 caractères entre guillemets. C'est l'équivalent d'un mot de passe : ne le donne à personne.

**2. Déploie le serveur**
1. Crée un compte gratuit sur <https://render.com> (« Sign in with GitHub » est le plus simple).
2. Ouvre ce lien : [Déployer sur Render](https://render.com/deploy?repo=https://github.com/Henry41113/ddddd/tree/claude/gta-six-ps5-stats-interface-uviixu).
3. Colle ton NPSSO dans le champ `PSN_NPSSO`, puis touche **Deploy Blueprint** / **Apply**.
   - Si le lien ne marche pas : **New → Web Service**, choisis le dépôt `Henry41113/ddddd` et la branche `claude/gta-six-ps5-stats-interface-uviixu`. Build : `npm ci --omit=dev`. Start : `npm start`. Offre **Free**. Dans **Environment**, ajoute `PSN_NPSSO` (ton jeton) et `ACCESS_KEY` (un mot de passe de ton choix).
4. Attends que le service passe à **Live**, en 2 à 3 minutes.

**3. Ouvre-le sur l'iPhone**
1. Dans Render, onglet **Logs** : une ligne `Sur ton iPhone, ouvre : https://….onrender.com/?key=…` apparaît. Touche ce lien. Sinon, construis-le toi-même : l'adresse du service suivie de `/?key=`, puis la valeur de `ACCESS_KEY` (onglet **Environment**).
2. Safari : **Partager → Sur l'écran d'accueil**.

C'est fini. Le serveur interroge le PSN en continu : présence, sessions, temps de jeu, trophées et compteurs, captures. Tu complètes le menu Stats à la main depuis l'iPhone.

**Bon à savoir**
- **HUD en direct :** l'argent, les étoiles et la santé lus à l'écran exigent un ordinateur (agent vision). Ces cartes restent vides sans lui.
- **Mise en veille :** l'offre gratuite de Render endort le serveur après 15 minutes sans visite. Le serveur se visite lui-même toutes les 10 minutes pour rester éveillé (750 h gratuites par mois, assez pour tourner en continu). S'il dort quand même, la première ouverture prend environ 30 secondes. Tu peux aussi créer un ping gratuit toutes les 10 minutes vers `https://….onrender.com/api/health` sur <https://cron-job.org>.
- **Historique :** l'offre gratuite n'a pas de disque permanent. Après un redéploiement ou un redémarrage, l'historique des sessions repart de zéro. Le temps de jeu, les trophées et la présence reviennent du PSN en une minute.
- **Jeton expiré :** le NPSSO expire au bout d'environ 2 mois. Le tableau de bord affiche alors une erreur de connexion PSN. Refais l'étape 1, puis remplace `PSN_NPSSO` dans **Environment** : Render redémarre tout seul.
- **Confiance :** ton NPSSO est stocké chez Render, en variable d'environnement privée. Il n'est jamais dans le dépôt GitHub, qui est **public**.

## Sur ton iPhone (avec un ordinateur à la maison)

<img src="docs/iphone.png" alt="Le tableau de bord sur iPhone" width="240" align="right">

L'iPhone sert d'**écran**. Le serveur, lui, doit tourner sur une machine allumée pendant que tu joues : PC, Mac, Raspberry Pi ou NAS. iOS ne peut pas faire tourner le serveur Node.js, et un navigateur ne peut pas se connecter lui-même au PSN.

1. Sur le PC : `npm start` (ou `npm run demo` pour essayer).
2. Le terminal affiche un **QR code** et un lien du type `http://192.168.1.20:8686/?key=…`. Tu les retrouves aussi sur le tableau de bord du PC, avec le bouton **Sur iPhone**.
3. iPhone sur le **même Wi-Fi** : vise le QR code avec l'appareil photo, puis touche le lien.
4. Dans Safari : **Partager → Sur l'écran d'accueil**. L'icône « GTA VI Stats » ouvre ensuite le tableau de bord en plein écran, comme une app, et la connexion se rétablit seule quand tu y reviens.

Sur l'iPhone tu as tout le tableau de bord en direct, et tu peux y **recopier une valeur du menu Stats** pendant que tu joues (carte « Menu Stats »).

**Sécurité.** Le serveur écoute sur le réseau local (`HOST=0.0.0.0`). Les autres appareils doivent présenter la **clé d'accès** incluse dans le lien (`data/access-key.txt`). Elle est ensuite mémorisée par un cookie. Sans clé, on tombe sur une page « accès protégé ». Le PC du serveur n'en a pas besoin. Pour changer la clé, supprime `data/access-key.txt` et relance. `HOST=127.0.0.1` rend le tableau de bord invisible depuis le réseau.

**Ça ne s'ouvre pas ?**
- L'iPhone et le PC doivent être sur le même réseau. Le Wi-Fi invité des box isole souvent les appareils.
- Windows : au premier lancement, accepte la demande du pare-feu pour Node.js sur les réseaux **privés**.
- macOS : Réglages → Réseau → Coupe-feu, autorise `node`.
- iOS 14 et plus : si Safari demande l'accès au réseau local, accepte.

**Hors de chez toi (4G).** Installe [Tailscale](https://tailscale.com) (gratuit) sur le PC et sur l'iPhone. Le serveur affiche alors aussi une adresse `100.x.y.z` qui marche depuis n'importe où, sans ouvrir de port sur ta box. N'expose pas le port 8686 directement sur Internet.

### Réglages PS5 conseillés

- **Paramètres → Captures et diffusions → Captures → Envoi automatique : activé** (source 5). Prends ensuite une capture (bouton Créer) du menu Stats : elle arrive dans le tableau de bord en une à deux minutes et l'agent `--source folder` la lit.
- **Paramètres → Système → Lecture à distance : activée** (source 6 via Remote Play).
- **Paramètres → Système → HDMI → Activer HDCP : désactivé**, seulement si tu utilises une carte d'acquisition.

## Agent vision (HUD en direct)

```bash
cd vision
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

Choisis une source d'image :

```bash
# A. Remote Play direct, sans matériel : pip install chiaki-py, puis appairage
#    (PS5 → Paramètres → Système → Lecture à distance → Associer un appareil → code PIN).
#    Voir les exemples de chiaki-py pour créer vision/registration.json.
python agent.py --source chiaki --registration registration.json

# B. Carte d'acquisition HDMI (ou caméra virtuelle d'OBS)
python agent.py --source capture --device 0 --preview

# C. Une zone de ton écran (appli PS Remote Play officielle, Chiaki, projecteur OBS…)
python agent.py --source screen --region 0,0,1920,1080

# D. Les captures cloud téléchargées par le serveur (lecture du menu Stats)
python agent.py --source folder
```

Le jeton de l'agent est affiché au démarrage du serveur et enregistré dans `data/ingest-token.txt` ; l'agent le lit tout seul.

**Calibration (indispensable pour la source 6)** : la position du HUD dépend de la marge d'affichage réglée dans le jeu. Prends une capture en jeu avec l'argent, les étoiles et les barres visibles, puis :

```bash
python calibrate.py --image ma_capture.jpg      # trace un rectangle par élément
python agent.py --source image --image ma_capture.jpg --dry-run   # vérifie la lecture
```

Les zones sont enregistrées dans `vision/rois.local.json`. Les valeurs de `rois.json` ne sont qu'un point de départ approximatif.

## Fonctionnement

```
PS5 ──(PSN)──────────► server/collectors/psn.js ─┐
PS5 ──(cloud captures)► data/captures/ ──► agent ─┤
PS5 ──(Remote Play / HDMI)──────────────► agent ─┼─► server/store.js ──WebSocket──► public/ (tableau de bord)
Toi ──(saisie manuelle)──────────────────────────┘
```

- `server/psn/` : authentification NPSSO → jetons (rafraîchis automatiquement) et appels à l'API non officielle du PSN.
- `server/collectors/psn.js` : boucles d'interrogation à fréquence adaptative (plus rapide quand tu joues, plus lente sinon), avec pauses automatiques si le PSN limite les requêtes. Budget typique en jeu : environ 110 requêtes par tranche de 15 minutes.
- `server/gta6.js` : logique propre à GTA VI (détection du jeu, chapitres, compteurs, diff des trophées).
- `vision/` : OCR du HUD (RapidOCR ou Tesseract) et des écrans de stats, avec lissage des lectures.
- `server/access.js` : clé d'accès des autres appareils et adresses du réseau local (QR code).
- API : `GET /api/state`, WebSocket `/ws`, `POST /api/manual/stats` (libres depuis ce PC, clé d'accès sinon), `POST /api/ingest/hud` et `POST /api/ingest/stats` (jeton de l'agent), `GET /api/connect` (liens et QR codes pour l'iPhone, depuis ce PC uniquement).

## Tests

```bash
npm test
```

## Limites connues

- L'API PSN n'est pas officielle : Sony peut la modifier à tout moment. Le hash de la requête Activités est surchargeable via `PSN_ACTIVITIES_HASH`.
- Le compteur de temps de jeu du PSN avance par paliers. Pendant une session, le tableau de bord l'extrapole à partir de la dernière valeur reçue.
- Le « % histoire » exact vient du menu Stats (OCR ou saisie manuelle). Sinon il est estimé à partir des trophées de chapitre.
- On ne sait pas encore si GTA VI fournit des cartes d'Activités PS5 : si ce n'est pas le cas, la source est simplement marquée « indisponible ».
- L'OCR du HUD a été validé sur des images de synthèse. Sur le vrai jeu, il faut calibrer les zones et, au besoin, les plages de couleur des barres.

Projet non officiel, sans lien avec Rockstar Games, Take-Two ou Sony Interactive Entertainment.
