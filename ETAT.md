# État du projet : point de reprise

Dernière mise à jour : 23/12/2026. Lire ce fichier en début de session pour reprendre le travail.

## Fait

1. **Refonte professionnelle de l'interface** (commit fae06c2), en production sur Vercel.
   - Thème graphite et provenance affichée sur chaque donnée.
   - Exports MD, PDF et JSON ; historique ; réglages v2.
2. **Amélioration des dorks** : commit « Dorks améliorés ».
   - Générateurs : `app/sources/dorks.py` (serveur) et bloc DORKS de `app/static/engine.js` (mode autonome). Les deux sont identiques et `tests/test_dorks.py` vérifie leur parité via Node.
   - Qwant ajouté comme 4e moteur.
   - Nouveaux jeux de dorks :
     - SIREN, avec le numéro de TVA déduit ;
     - adresse BAN ;
     - IP, avec `ip:` sur Bing ;
     - téléphone étranger.
   - Personne : les deux ordres du nom, Copains d'avant, généalogie et avis de décès, presse régionale.
   - Dork « Zone » qui utilise le département choisi dans les réglages (personne, entreprise).
   - E-mail pro : dorks sur le site du domaine et sur les autres adresses du domaine.
   - Téléphone : 3 écritures maximum par requête (limite de 32 mots de Google).
   - Domaine : répertoires ouverts, dépôts de code, pastes, signalements d'arnaque.
   - Les dorks personne, entreprise et SIREN s'affichent même si l'API publique ne répond pas, car ils sont émis avant les appels réseau.
   - 32 tests passent.

3. **Refonte interface v3 « pro sobre »** (toute l'app) : nouveau `app.css`, identifiants HTML inchangés.
   - Palette zinc, rayons 10–14 px, pastilles, onglets à pastille active, fiches ombrées, stats en tuiles.
   - Pluie matricielle et lignes CRT supprimées ; Réglages > Apparence : couleur d'accent (émeraude, bleu, violet, ambre) et mode compact.
   - Cache du service worker passé à `osintfr-v5`.
   - En production (commit 7113154, déploiement READY). Migration vers le dépôt `osint` en attente : l'application Claude GitHub n'y a pas accès.

## Reste à vérifier

- Rendu visuel de la carte « Recherches web : … » dans le navigateur. Pas encore capturé.

## Demandé par l'utilisateur, pas commencé

0. **Ignorer `gh-pages` sur Vercel** : chaque push sur `gh-pages` (site autonome publié par GitHub Actions) déclenche un build Vercel en erreur `FASTAPI_ENTRYPOINT_NOT_FOUND`. Sans effet sur la prod. Piste : `git.deploymentEnabled: {"gh-pages": false}` dans `vercel.json`.

1. **« Ajout dorks pour identité française »** : nouveau jeu de dorks orienté identité, sur sources publiques. Pistes :
   - nom + date ou lieu de naissance ;
   - Légifrance / JORF (changements de nom, naturalisations, décorations) ;
   - avis de décès, Geneanet ;
   - annuaires (PagesJaunes, 118 712) ;
   - ordres professionnels (médecins, avocats, architectes) ;
   - listes électorales publiées et comptes rendus municipaux ;
   - presse régionale, réseaux sociaux.
   - Maintenir la parité Python/JS et l'étendre dans `tests/test_dorks.py`.

## Mémo technique

- Tests : `.venv/bin/python -m pytest -q tests`.
- Syntaxe JS : `node --check app/static/engine.js`.
- Serveur local : `OSINT_TOKEN=demo-token-123 .venv/bin/python -m uvicorn app.main:app --port 8077`.
- Site statique : `bash scripts/build_pages.sh <dossier>` puis `python3 -m http.server`.
- Playwright : proxy Chromium `http://127.0.0.1:36897`, bypass localhost.
  - Les fiches sont des `article.rec`.
  - Réglages dans localStorage, clé `osintfr.settings` (ex. `{dep:'33'}`).
  - Le bac à sable bloque les API FR en navigateur (« Failed to fetch ») : normal.
- Vercel : équipe brice (team_O9Glom7xMsjfP6OGmUwX0NWt), projet ddddd (prj_pmel152pXp7PVaLyykV215zeZoII).
  - Déploiement automatique à chaque push sur `claude/osint-multi-source-iphone-5h1ebe`.
  - URL : https://ddddd-brice-f396.vercel.app
- Cache du service worker : `osintfr-v5` (à incrémenter quand les fichiers statiques changent).
