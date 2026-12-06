# Vidéo TikTok « 5 astuces de productivité »

Vidéo verticale 1080x1920, 30 s, 30 fps, sans son : `video/5_astuces.mp4`.

## Régénérer

Prérequis : Python 3, `ffmpeg`.

```bash
pip install -r requirements.txt
python3 make_video.py
```

Les textes, couleurs et durées se modifient en tête de `make_video.py` (`TIPS`, `HOOK_*`, `OUTRO_TEXT`, `INTRO`/`TIP`/`OUTRO`).

# Vidéo TikTok « 5 secrets GTA 6 pour devenir riche »

Vidéo verticale 1080x1920, 20 s, sans son : `video/gta6_5_secrets.mp4`.
Angle argent + secret (d'après les TikToks GTA 6 qui surperforment, analysés avec vidIQ). Accroche en 1 s, compte à rebours 5 → 1 avec HUD d'étoiles, sous-titres mot par mot,
transitions glitch + zoom, ville néon en parallaxe avec gyrophares (tout est dessiné, aucun asset du jeu).
Police : Inter Display Black (`/usr/share/fonts/opentype/inter/`).

```bash
python3 make_gta6_video.py
```

Son conseillé à ajouter dans TikTok : « Midnight City » (M83), très utilisé sur les tutos GTA 6.

# Formats « musique seule » pour l'actu gaming

Aucune voix off : le texte porte tout, il suffit d'ajouter un son TikTok.
Vidéos 1080x1920, sans piste audio, dans `video/formats/`. Générées par `make_formats.py`
(moteur commun : `tiktok_kit.py`, aussi utilisé par `make_gta6_video.py`).

```bash
python3 make_formats.py                 # tous les formats
python3 make_formats.py vrai_faux       # un seul (noms ci-dessous)
```

Mets le nom de ton compte dans `BRAND` en tête de `make_formats.py`.
Les animations tombent sur une grille à 120 BPM (1 temps = 0,5 s) : dans TikTok, cale le départ du son.

| Fichier | Durée | Format (inspiré de) | Son conseillé |
|---|---|---|---|
| `flash_record.mp4` | 7 s, boucle | Fiche flash info (fiches texte + musique à 1,4 M de vues) | « Flower In A Hurricane » (BO de GTA VI) |
| `flash_pc.mp4` | 7 s, boucle | idem | « Midnight City » (M83) |
| `flash_witcher.mp4` | 7 s, boucle | idem | « Flower In A Hurricane » |
| `vrai_faux.mp4` | 15 s | Vrai ou faux en 3 infos (vidéos qui démentent une rumeur) | son original « Grand Theft Auto VI » |
| `face_a_face.mp4` | 15 s | Duel GTA V / GTA VI (comparaisons à 3,9 M et 9,9 M de vues) | phonk rythmé |
| `classement.mp4` | 12 s | Course de barres | « Midnight City » (M83) |
| `pronostic.mp4` | 10 s | « Qui sera le jeu de l'année ? », vote en commentaire | « Midnight City » (M83) |
| `evolution_prix.mp4` | 12,7 s | Courbe « évolution » : prix de chaque GTA en $ d'aujourd'hui (vidéos évolution à 9,9 M de vues) | phonk rythmé |
| `chiffres_fous.mp4` | 15 s | 5 chiffres fous, compteurs qui défilent (fiches texte + musique) | « Flower In A Hurricane » |

À publier avant le 10 décembre : `flash_witcher` et `pronostic` (The Game Awards, nuit du 10 au 11 déc., 1h30 heure de Paris).

## Sources des chiffres

- 3,79 Md$ le 1er jour, 32,5 M d'exemplaires en précommande, note Metacritic de 99, prix de 79,99 $ : communiqué Take-Two du 20/11/2026.
- GTA V : 800 M$ le 1er jour (Take-Two, 2013), près de 235 M d'exemplaires (Take-Two, nov. 2026), prix de 59,99 $, Metacritic 97.
- 59,99 $ de 2013 valent environ 86 $ de 2026 (Bolder Apps, calcul sur l'indice des prix BLS).
- Classement du 1er jour en dollars 2026 : New York Times, 27/11/2026.
- Spider-Man: Brand New Day, 2,5 Md$ : BBC, 20/11/2026.
- Pas de fléchettes ni de bowling : Rob Nelson (Rockstar North) à VGC, 19/11/2026.
- Pas de version PC annoncée : IGN, 02/12/2026. Pas de mode online annoncé ; « probablement l'an prochain » selon Jason Schreier (non confirmé).
- The Witcher et The Game Awards : IGN, Polygon, GameSpot, 03/12/2026.
- Nommés au titre de jeu de l'année et date : The Game Awards, GamesIndustry.biz.
- Prix de chaque GTA en dollars d'octobre 2026 (indice BLS) : FactsFigs (13/11/2026), Bolder Apps ; mêmes ordres de grandeur chez GGRecon, Technobezz, Marketplace.
- 39 M de joueurs, 683 M d'heures et 17,4 h en moyenne sur PS5 du 19 au 22/11 : PlayStation Blog, 23/11/2026 (683 M h ≈ 78 000 ans : calcul).
- BO n°1 du Billboard 200 avec 165 000 unités : Billboard, 29/11/2026 ; GamesIndustry.biz.
- 15 000 répliques pour Brian : Stephen Root sur NBC (TODAY), rapporté par Insider Gaming et IGN, 05/12/2026.

## Légendes prêtes à coller

- flash_record : « GTA 6 : 3,79 milliards de dollars en 24 h, le plus gros lancement de l'histoire du divertissement. GTA V avait fait 800 M$ en 2013. #gta6 #gtavi #gaming #actujv »
- flash_pc : « GTA 6 sur PC ? Pas encore : Rockstar n'a rien annoncé. Méfiez-vous des fausses "versions PC". #gta6 #gta6pc #gaming »
- flash_witcher : « The Witcher 4 aux Game Awards ? Keighley et CD Projekt Red ont teasé le 3 décembre. Rendez-vous dans la nuit du 10 au 11. #thewitcher4 #gameawards #gaming »
- vrai_faux : « Vrai ou faux spécial GTA 6. Ton score ? #gta6 #vraioufaux #gaming »
- face_a_face : « GTA V vs GTA VI : 3-3. Team GTA V ou team GTA VI ? #gta6 #gta5 #gaming »
- classement : « Les plus gros 1ers jours de l'histoire du jeu vidéo. GTA VI fait ×3 sur GTA V. #gta6 #records #gaming »
- pronostic : « Qui sera le jeu de l'année aux Game Awards ? Commente ton numéro. #gameawards #goty #gaming »
- evolution_prix : « Le prix de chaque GTA en dollars d'aujourd'hui : GTA 6 est en fait le moins cher de la série. #gta6 #gta #gaming »
- chiffres_fous : « 5 chiffres fous sur GTA 6. Le n°1 : 683 millions d'heures jouées sur PS5 en 4 jours. #gta6 #gaming #records »

# Versions avec voix off (`video/voix/`)

Les 11 vidéos existent aussi avec une voix off française (voix « Victoria », générée avec vidIQ).
Les versions muettes restent dans `video/` et `video/formats/`.

- `voix_off.py` contient les textes calés sur chaque scène. Il mixe chaque phrase à l'instant de sa scène,
  l'accélère jusqu'à ×1,3 si elle déborde, fige la dernière image si besoin, et normalise le son à −14 LUFS.
- `audio/voix/` contient les 50 phrases en MP3, silences retirés.
- `vrai_faux` et `face_a_face` ont été rendues plus lentes pour laisser parler la voix
  (`make_formats.py vrai_faux_long face_a_face_long`, 19 s et 23 s).
- Dans TikTok, ajoute la musique à volume bas (10 à 20 %) pour que la voix reste claire.

```bash
python3 voix_off.py   # remixe les 11 vidéos à partir des MP3 de audio/voix/
```

# Vidéo « Opinion impopulaire : GTA 6 ne mérite pas d'être jeu de l'année »

Format « hot take » à contre-courant, pour faire réagir. Chaque argument est vrai et sourcé
(Numerama, Digital Foundry, GamesRadar+, IGN, VGC). Pas d'attaque contre une personne,
pas de polémique politique, pour éviter signalements et sanctions.
Vidéo finale : `video/publication/opinion_goty.mp4` (28 s, voix + bruitages, couverture en première image).

```bash
python3 audio_opinion.py piper        # voix gratuite locale (Piper) -> audio/opinion/line_*.mp3
python3 audio_opinion.py durations    # cale les scènes sur la durée réelle de la voix
python3 make_formats.py opinion_goty  # rend la vidéo
python3 audio_opinion.py mix          # voix + bruitages synthétisés + couverture
```

- **Voix :** Piper, modèle `fr_FR-siwis-medium` (rhasspy/piper-voices, jeu de données SIWIS, licence CC BY 4.0).
  Le modèle (63 Mo) n'est pas versionné : le télécharger dans `audio/opinion/piper/` (voir `.gitignore`).
  Le texte de la voix (`LINES` dans `audio_opinion.py`) utilise une orthographe phonétique
  (« Jé Té A six », « Pé Èsse 5 », « Rézidènte Ivil ») ; le texte à l'écran reste normal.
  La prononciation a été contrôlée par reconnaissance vocale (Whisper « small », en local).
- **Bruitages :** générés par ffmpeg (whoosh, explosion grave, impacts, « pop ») : aucun son externe, aucun souci de droits.
- **Légende proposée :** « Opinion impopulaire : GTA 6 ne mérite pas d'être jeu de l'année 🏆❌ 30 fps, aucune mission
  rejouable, ni PC ni online… Change mon avis en commentaire 👇 Sources : Numerama, GamesRadar+, IGN, VGC.
  #gta6 #gameawards #opinionimpopulaire #jeuxvideo #gamingfr »

## Variante « WTF » : « GTA 6, c'est Les Sims » (`video/publication/opinion_sims.mp4`, 24 s)

Même principe, ton absurde : 5 vraies mécaniques du jeu cochées comme une liste des Sims
(bricoler à la maison, salle de sport, méditation, entretien du couple, rentrer dormir),
chute « 13 ans d'attente… pour Les Sims à Miami », boutons TEAM SIMS / TEAM GTA.
Sources à l'écran : jeuxvideo.com, GGRecon, joueurs sur r/GTA6.

```bash
python3 audio_opinion.py piper opinion_sims && python3 audio_opinion.py durations opinion_sims
python3 make_formats.py opinion_sims && python3 audio_opinion.py mix opinion_sims
```

Légende proposée : « GTA 6 c'est Les Sims et personne n'ose le dire 💀 Bricolage, salle de sport, méditation…
Dis-moi que j'ai tort 👇 #gta6 #lessims #gaming #jeuxvideo #gamingfr »

## « Arrête de payer ChatGPT » : IA gratuites (`video/publication/ia_gratuite.mp4`, 38 s)

Contre-pied « argent jeté », puis 4 IA gratuites (ChatGPT, Gemini, DeepSeek avec l'avertissement
« données hébergées en Chine », Claude) et la chute « top 3 à moins d'1 point ».
Sources à l'écran : TechRadar (correction OpenAI du 26/11), pages tarifs OpenAI / Google / Anthropic,
politique de confidentialité DeepSeek, classement BenchLeader du 06/12/2026.

# Série « ragebait → vraie info » du dimanche 6 décembre 2026

Accroche choc ou opinion inverse dès la première seconde, puis retour aux faits sourcés.
Ressorts de rétention ajoutés au moteur (options des fiches `HOT` dans `make_formats.py`) :
barre de progression en haut (`progress`), cartes numérotées (`icon="num"`), pastille « la suite
arrive » pendant les arguments (`teaser`), révélation gardée pour la fin, question finale qui
renvoie à l'accroche (boucle).

```bash
for n in gta6_pc gta6_tue gta6_fini; do
  python3 audio_opinion.py piper $n && python3 audio_opinion.py durations $n
  python3 make_formats.py $n && python3 audio_opinion.py mix $n
done
# régénérer une seule phrase de voix : ONLY=3 python3 audio_opinion.py piper gta6_pc
```

| Vidéo | Accroche | Vraie info | Sources à l'écran |
| --- | --- | --- | --- |
| `gta6_pc.mp4` (33 s) | « GTA 6 sur PC ? T'as été piégé. » | Aucune version PC officielle ; faux téléchargements piégés (124 dépôts, 59 comptes, Defender neutralisé, Cobalt Strike) ; les plaintes de Take-Two évoquent une future sortie commerciale | Rockstar Support, Flare (04/12), PCMag (04/12) |
| `gta6_tue.mp4` (35 s) | « Le jeu vidéo est mort. Merci GTA 6. » | Autres jeux PS5 −38 % de joueurs/jour, Call of Duty −56 %, Battlefield 6 −57 %, Cyberpunk −63 %, GTA 6 27,6 M/jour ; Fortnite record absolu samedi (19,4 M simultanés) | Sensor Tower (03/12), Epic Games, Fortnite.gg |
| `gta6_fini.mp4` (27 s) | « Personne n'a terminé GTA 6. » | 3,5 % des joueurs PlayStation ont vu la fin (02/12) ; 44 % n'avaient pas fini le chapitre 1 (28/11) ; 36 h en 11 jours ; 80 h pour un patron de Rockstar North ; Luis Enrique dit l'avoir fini | Forbes, GGRecon/SynchPulse, Sensor Tower, Rob Nelson, RMC Sport |

Légendes proposées (5 hashtags max) :
- « Tu as téléchargé GTA 6 sur PC ? ⚠️ Lis ça avant de lancer quoi que ce soit… et reste jusqu'à la fin pour l'indice de Take-Two 👀 #gta6 #gta6pc #pcgaming #arnaque #gamingfr »
- « Le jeu vidéo est mort… merci GTA 6 ? 💀 Les chiffres sont violents, mais un jeu a riposté samedi 👇 #gta6 #fortnite #callofduty #jeuxvideo #gamingfr »
- « Personne n'a terminé GTA 6 (même pas toi) 😭 Et Luis Enrique dit l'avoir fini… Tu en es à quel chapitre ? 👇 #gta6 #psg #luisenrique #jeuxvideo #gamingfr »

# « Des failles dans le chiffrement d'Internet » (`video/publication/ia_cadenas.mp4`, 20 s)

Actu IA × cybersécurité du 5 décembre 2026 (communiqué commun OpenAI × Anthropic). Scènes visuelles animées
(`ia_cadenas.py` : cadenas qui se fissure, gyrophare, calendrier, téléphone) plutôt que des cartes de texte ;
sous-titres mot par mot ; la dernière phrase reboucle sur l'accroche. Dossier complet (veille, sources, script,
storyboard, packaging, contrôle qualité) : `production/ia_cadenas.md`. Règles éditoriales permanentes : `CLAUDE.md`.

```bash
python3 audio_opinion.py piper ia_cadenas && python3 audio_opinion.py durations ia_cadenas
python3 make_formats.py ia_cadenas && python3 audio_opinion.py mix ia_cadenas
```
