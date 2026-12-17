# Plan de développement — OSINT//FR

Coche une case quand c'est fait : sur GitHub, ouvre ce fichier, touche le crayon ✏️ et remplace `[ ]` par `[x]`.
Repères d'effort : **S** = moins d'une heure · **M** = une demi-journée · **L** = un jour ou plus.

---

## ✅ Déjà fait

- [x] Interface PWA façon terminal, pensée pour l'iPhone (plein écran, zones sûres, écran d'accueil)
- [x] Détection automatique du type de cible : e-mail, téléphone, SIREN/SIRET, entreprise, personne, adresse, domaine, IP, pseudo
- [x] Pivots cliquables, piste d'enquête, dossier exportable (Markdown, JSON, partage iOS), historique
- [x] Mode complet (serveur) : maigret (plus de 3 000 sites), holehe, API publiques françaises
- [x] Mode autonome (sans serveur) : `engine.js` exécuté dans Safari
- [x] Mise en ligne sur Vercel (https://ddddd-brice-f396.vercel.app), redéploiement à chaque push
- [x] Docker, `render.yaml`, tests pytest (22)

---

## Phase 1 — Fiabiliser ce qui est en ligne

Objectif : chaque recherche du mode autonome marche sur un vrai iPhone, sans erreur muette.

- [ ] Tester sur iPhone chaque type de cible (une recherche réelle par type) et noter ce qui échoue — **S**
- [ ] Vérifier le CORS de crt.sh et d'apicarto (cadastre) depuis Safari ; sinon, afficher un lien de repli propre — **S**
- [ ] Message clair quand une source est indisponible (« source hors service, réessaie », plutôt qu'une carte vide) — **S**
- [ ] Numéro de version visible + nettoyage automatique du cache du service worker à chaque déploiement — **S**
- [ ] Trancher GitHub Pages : l'activer, ou supprimer `.github/workflows/pages.yml` maintenant que Vercel suffit — **S**
- [ ] Tests automatiques de `engine.js` (Node, réseau simulé) : détection, téléphone, Luhn SIREN — **M**
- [ ] GitHub Actions : lancer pytest + tests JS à chaque push — **S**

## Phase 2 — Rapprocher le mode autonome du mode complet (fonctions Vercel)

Objectif : retrouver le scan de pseudos et l'opérateur téléphonique sans serveur à gérer.

- [ ] Petit relais Vercel (`/api/…`) pour les API qui refusent les appels depuis le navigateur — **M**
- [ ] Scan de pseudo côté Vercel : la liste de sites découpée en lots, chaque lot traité par une fonction, résultats en direct — **L**
  - [ ] À valider d'abord : durée maximale d'une fonction sur ton offre Vercel, et blocages éventuels par les sites
- [ ] Opérateur d'origine d'un numéro : intégrer le fichier public ARCEP des blocs de numéros attribués (MAJNUM) — **M**
- [ ] Protéger le relais : limite de requêtes par minute, aucun journal des cibles recherchées — **S**

## Phase 3 — Nouvelles sources (France, sans clé)

- [ ] **Associations** : annonces du Journal officiel (JOAFE) — création, dirigeants, objet — **M**
- [ ] **Immobilier** : ventes DVF autour d'une adresse (prix, date, surface) affichées dans la carte adresse — **M**
- [ ] **Archives web** : Wayback Machine pour un domaine ou une URL (premières et dernières captures) — **S**
- [ ] **URL** : nouveau type de cible (domaine + archives + liens d'analyse) — **S**
- [ ] **Marchés publics** : BOAMP pour une entreprise (attributions, montants) — **M**
- [ ] **Photo** : lecture des métadonnées EXIF (GPS, appareil, date) directement dans le téléphone, rien n'est envoyé — **M**
- [ ] **Photo** : liens de recherche d'image inversée (Google Lens, Bing, Yandex, TinEye) — **S**

## Phase 4 — Confort d'enquête sur iPhone

- [ ] Lancer une recherche depuis la feuille de partage iOS ou un Raccourci (`…/#q=cible`) — **S**
- [ ] Plusieurs dossiers (un par enquête), avec notes libres sur chaque carte — **M**
- [ ] Carte des liens : graphe des pivots (personne → société → adresse → voisins) — **L**
- [ ] Export PDF du dossier, propre et daté — **M**
- [ ] Recherche dans l'historique et dans les dossiers — **S**
- [ ] Verrouillage de l'appli (Face ID par passkey) et chiffrement local du dossier — **M**

## Phase 5 — Mode complet hébergé (optionnel)

- [ ] Déployer le serveur sur Render (bouton du README, compte Render à ton nom) — **S**
- [ ] Faire pointer l'appli Vercel vers ce serveur quand il répond, sinon rester en mode autonome — **M**
- [ ] Mettre à jour automatiquement la base de sites de maigret (une fois par mois) — **S**

## Garde-fous (à garder en tête à chaque phase)

- [ ] Aucune donnée de recherche stockée hors de l'iPhone ; pas de statistiques de visite
- [ ] Mention légale visible : RGPD, collecte déloyale (art. 226-18 du Code pénal)
- [ ] Pas de module qui déclenche un e-mail ou un SMS chez la personne recherchée
