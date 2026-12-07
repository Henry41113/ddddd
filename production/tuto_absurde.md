# TikTok « Tuto absurde : si ton chien te xabab le grand monarque » : dossier de production

Vidéo : `video/publication/tuto_absurde.mp4` (1080x1920, ~26,6 s, voix + musique + bruitages, sous-titres intégrés).

## 1. Intention

Format humoristique, sans actualité : un tutoriel parfaitement sérieux (ton posé, « étape un », « étape deux »,
précautions d'usage) appliqué à un problème qui n'a aucun sens. Le rire vient du contraste entre la forme
(tuto pédagogique, images réalistes d'un salon ordinaire) et le fond (vocabulaire inventé traité comme du jargon technique).

Contrôle éditorial adapté au genre :
- **Aucune affirmation factuelle** : pas de source à vérifier. Rien ne peut être pris pour un vrai conseil
  (aucun geste dangereux pour l'animal, aucun produit, aucune santé).
- **Pas de faux-semblant** : c'est de la fiction assumée ; les plans sont générés par IA et déclarés comme tels sur TikTok
  (option « contenu généré par IA »).

## 2. Narration

| Ressort | Où |
|---|---|
| PROMESSE | 0-4 s : le problème absurde et sa « solution simple », énoncés comme une évidence (phrase demandée, reprise telle quelle) |
| FIL CONDUCTEUR | la méthode en 2 étapes numérotées |
| PROGRESSION | chaque phrase ajoute une règle plus précise et plus absurde : la manche *gauche du chien*, *le sens du fromage*, *jamais le mardi* |
| TENSION | est-ce que ça va marcher ? le plan du face-à-face (cardigan sur la tête, regard « droit dans les genoux ») |
| RÉCOMPENSE | « Et voilà. Grand monarque récupéré. » : la couronne, volée par le chien au premier plan, est revenue sur la tête de l'humain |
| CONCLUSION / BOUCLE | la musique s'arrête net, gros plan sur un chat : « si c'est le chat qui te xabab… je ne peux plus rien pour toi » ; appel naturel à une partie 2 |

## 3. Script (voix, minutage réel)

| Temps | Plan | Voix |
|---|---|---|
| 0,10-1,99 | s1 chien couronné | Si ton chien te xabab le grand monarque, |
| 2,11-3,89 | s2 cardigan sur une chaise | tu dois simplement t'allo-doudou le cardigan. |
| 4,21-7,94 | s3 mains, manche | Étape un : tu prends le cardigan par la manche gauche. La gauche du chien. |
| 8,24-10,60 | s4 mains, fromage | Tu le plistronnes trois fois, dans le sens du fromage. |
| 10,85-13,39 | s4 + tampon | Jamais le mardi. Le mardi, il glouve. |
| 13,71-17,16 | s5 cardigan sur la tête face au chien | Étape deux : cardigan sur la tête, et tu fixes ton chien droit dans les genoux. |
| 17,46-19,05 | s6 chien qui penche la tête | Il va te dé-xababer tout doucement. |
| 19,30-21,36 | s7 humain couronné | Et voilà. Grand monarque récupéré. |
| 21,91-26,33 | s8 chat | Par contre, si c'est le chat qui te xabab… Là, je ne peux plus rien pour toi. |

## 4. Réalisation

- **Plans** : 8 plans vidéo générés en local par **AnimateDiff-Lightning** (ByteDance, open source, 4 étapes)
  sur la base photoréaliste SD 1.5 **epiCRealism**. Pas de GPU dans l'environnement : environ 8 min de calcul par plan
  de 2 s (16 images, 448x768), puis interpolation de mouvement à 30 i/s, ralenti léger, aller-retour si le plan
  doit durer plus longtemps, montée en 1080x1920, lente poussée de caméra et grain léger.
  Wan 2.1, LTX-Video ou HunyuanVideo auraient donné mieux, mais ils demandent un GPU.
- **Direction artistique** : un salon ordinaire en lumière naturelle, filmé « au téléphone » comme un vrai tuto maison ;
  un seul décor, les mêmes objets d'un plan à l'autre (chien golden retriever, cardigan beige, couronne dorée).
  Le chat final est dans la pénombre, avec une poussée de caméra plus forte : changement d'ambiance.
- **Texte à l'écran** : une seule piste (sous-titres de 4 mots maximum, mot prononcé en jaune) et des étiquettes
  de 3 mots maximum (« TUTO », « ÉTAPE 1 », « ÉTAPE 2 », tampon rouge « JAMAIS LE MARDI »).
- **Son** : voix Piper `fr_FR-siwis-medium` (CC BY 4.0), musique de tuto guillerette synthétisée (cordes pincées
  Karplus-Strong, do-sol-la mineur-fa, 104 BPM), arrêt « disque qui ralentit » sur le chat, grondement grave,
  « pop » sur les étiquettes, coup de tampon, « ding » sur la réussite. Tout est synthétisé : aucun souci de droits.
  Mixage normalisé à −14 LUFS.

```bash
HF_HUB_DISABLE_XET=1 python3 production/tuto_absurde/gen_clips.py      # plans (≈ 1 h sur CPU)
python3 production/tuto_absurde/voix.py synth && python3 production/tuto_absurde/voix.py align
python3 production/tuto_absurde/montage.py music && python3 production/tuto_absurde/montage.py render
```
Autre prise d'un plan : `SEED=7 python3 production/tuto_absurde/gen_clips.py s5`, puis l'indiquer dans
`video/tuto_absurde/takes.json` (`{"s5": "s5_7.mp4"}`).

### Prises retenues et rejetées

AnimateDiff sur SD 1.5 ne sait pas représenter « un cardigan posé sur la tête » (il dessine un bonnet) et, quand on
lui demande des mains qui manipulent un cardigan, il cadre sur un buste féminin : ces prises ont été jetées.
Les plans qui demandaient un humain ont été réécrits sans personne :

| Plan | Retenu | Rejeté |
|---|---|---|
| s2 « …le cardigan » | cardigan vide sur un crochet mural | une chaise vide, sans cardigan |
| s3 « étape un… manche gauche » | cardigan sur cintre, poussée de caméra vers une manche | buste cadré de près |
| s4 « plistronnes… fromage » | laine tressée en nœud autour d'un fruit jaune (pas de fromage visible) | buste cadré de près |
| s5 « étape deux… droit dans les genoux » | plan subjectif : le chien lève les yeux vers la caméra | bonnet au lieu du cardigan, pas de chien |
| s6 « dé-xababer » | gros plan, tête penchée (graine 7) | chiot, incohérent avec s1 (graine 42) |
| s7 « grand monarque récupéré » | couronne dorée trônant sur le cardigan drapé (graine 7) | chien à deux têtes (graine 42) |

## 5. Contrôle après rendu

- Prononciation contrôlée par Whisper « small » en local. Tous les mots réels sont reconnus. Les mots inventés passent
  (« xabab » entendu « gzabab », « t'allo-doudou » entendu « t'allou doudou » / « à l'eau doudou », homophones).
  « plistronnes » est écrit « plisstronnes » dans le texte prononcé (sinon il est entendu « plus stronne »).
- Mix final retranscrit par Whisper : tout le texte est reconnu, la musique ne masque pas la voix.
  Son : −14,6 LUFS intégrés, crête à −1,5 dBFS. Image : 1080x1920, 30 i/s, 26,6 s.
- Planche de vignettes relue : sous-titres sur une ligne, étiquettes lisibles, pas de plan répété.
- Version accélérée testée puis abandonnée : au-delà, les mots inventés deviennent incompréhensibles.

## 6. Packaging TikTok

**Légende** : « Tuto que personne n'a demandé mais dont tout le monde a besoin 🐕👑 Et toi, ton chien t'a déjà xababé ? 👇
#tuto #humour #chien #absurde #pourtoi »

**Commentaire épinglé** : « Partie 2 : que faire si c'est le chat ? 😰 »

## 7. Ce qui reste en dessous des meilleurs comptes

- Voix de synthèse : le format « tuto absurde » fonctionne le mieux avec une vraie voix pince-sans-rire.
- Pas de face-cam : les meilleurs comptes jouent le tuto eux-mêmes, avec de vrais gestes.
- Plans générés : mouvement limité (2 s étirées), résolution d'origine de 448x768 montée en 1080p, détails parfois flous.

## 8. Publication

Publiée le 07/12/2026 sur TikTok (compte Astuces&ActusFR) via vidIQ : publique, commentaires autorisés,
musique confirmée, marquée « contenu généré par IA ». postId vidIQ : 201a1bee-6d3b-4d81-9c7a-a34b174dd6e8.
