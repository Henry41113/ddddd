# TikTok « Des failles dans le chiffrement d'Internet » : dossier de production

Vidéo : `video/publication/ia_cadenas.mp4` (1080x1920, 19,97 s, voix + bruitages, sous-titres intégrés).
Veille faite le dimanche 6 décembre 2026, en fin de journée.

## 1. Veille : les 5 opportunités évaluées

Notes sur 10, ce sont des estimations éditoriales et non des mesures.

| Sujet | Fraîcheur | Potentiel FR | Curiosité | Réaction | Compris en 20 s | Partage | Concurrence (10 = faible) | Total /70 |
|---|---|---|---|---|---|---|---|---|
| **OpenAI et Anthropic trouvent des failles dans le chiffrement d'Internet** (communiqué du 05/12 au soir, exclusivité Axios du 06/12) | 10 | 8 | 10 | 8 | 7 | 8 | 8 | **59** |
| Wallets Bitcoin de 2009 réveillés après l'alerte NSA (03-05/12) | 7 | 6 | 9 | 7 | 6 | 6 | 6 | 47 |
| CHU de Bordeaux : données de près de 4 millions de patients sur le dark web (04/12) | 8 | 9 | 6 | 8 | 8 | 7 | 5 | 51 |
| GTA VI entre à la BnF « aux côtés de Victor Hugo » (03/12) | 6 | 8 | 7 | 7 | 9 | 7 | 4 | 48 |
| Fortnite Infinite : vue à la 1re personne, « invasions », panne au lancement (05/12) | 9 | 7 | 6 | 6 | 7 | 6 | 3 | 44 |

**Choix : le chiffrement.** C'est le seul sujet qui croise IA, cybersécurité et tech, qui date de moins de 24 h
et qui touche tout le monde (le cadenas du navigateur). La couverture française en vidéo courte est encore faible :
en presse, on ne trouve que des articles (Journal du Geek, Presse-citron, Le Temps).
Sur X (en anglais), les posts « BREAKING » dépassent 300 000 vues (Polymarket, unusual_whales, The Spectator Index).

Limites de la veille, à dire honnêtement :
- TikTok Creative Center n'a pas pu être consulté directement (page dynamique). J'ai utilisé des relevés tiers datés :
  Tokchart et DiscoTok pour la France, Endless Radar, Virlo.
- La page Google Trends France renvoyée par l'outil était un cache ancien : elle n'a pas été utilisée.
- Le compte vidIQ n'a plus de crédits, donc pas de recherche des vidéos qui surperforment sur ce sujet.

## 2. Faits vérifiés, éléments rapportés, spéculations

**Vérifié sur source primaire**
- Des chercheurs d'OpenAI et d'Anthropic ont trouvé, « en testant des modèles pas encore sortis », des failles dans
  « une partie de la cryptographie qui protège Internet ». Ces failles « ont toujours existé », ne touchent pas les standards
  post-quantiques du NIST et ne sont « pas une menace immédiate pour le public ». Les entreprises ne publient
  ni leurs méthodes ni le calendrier de leurs découvertes. Source : communiqué commun, anthropic.com et openai.com, 05/12/2026.
- La NSA conseille d'« accélérer immédiatement » la transition vers la cryptographie post-quantique, en citant des
  découvertes signalées par des entreprises d'IA. Source : communiqué NSA du 02/12/2026.
  La CISA écrit : « pas de menace immédiate et généralisée ». Source : déclaration commune ONCD, NSA et CISA, 02/12/2026.
- À partir du 15 mars 2027, Chrome ne fera plus confiance aux autorités de certification qui utilisent une clé ECDSA P-256.
  Au 02/12, cela concerne environ 25 % des certificats TLS non expirés, et plus de 99 % de ceux-ci expirent avant cette date.
  Sources : blog Google du 03/12, Chrome Root Program (CCADB) du 04/12.
- Chrome 131+, Firefox 132+ (ordinateur) et Safari 26+ utilisent par défaut l'échange de clés hybride X25519MLKEM768.
  Sources : Cloudflare (liste de support PQC), Mozilla, Apple (support.apple.com/122756).
  Mozilla annonce que 52 % des connexions Firefox sont déjà protégées (03/12/2026).

**Rapporté, non confirmé par les intéressés (absent de la vidéo)**
- La NSA aurait demandé aux deux laboratoires de suspendre leurs recherches (New York Times, repris par l'AFP).
- Bitcoin a perdu 12 % le 03/12 (CNBC). Le lien avec l'avis de la NSA vient des médias crypto, pas d'une faille démontrée.

**Spéculation (exclue de la vidéo)**
- « P-256 est cassé » : Bruce Schneier dit le tenir d'une « source fiable ». Aucune preuve publique, aucun organisme ne l'a confirmé.

## 3. Script intégral (voix off, minutage réel)

| Temps | Partie | Voix |
|---|---|---|
| 0,00-4,04 | ACCROCHE | OpenAI et Anthropic ont trouvé des failles dans une partie du chiffrement d'Internet. |
| 4,04-5,78 | CURIOSITÉ | En testant leurs IA inédites. |
| 5,78-8,20 | VALEUR | La NSA demande de changer de serrure. |
| 8,20-11,14 | VALEUR | Le 15 mars, Chrome bannira une clé très utilisée. |
| 11,14-14,45 | RÉVÉLATION | Pas de menace immédiate. La nouvelle serrure existe déjà. |
| 14,45-17,73 | RÉVÉLATION (démo) | Ton navigateur l'utilise sûrement. Son nom : ML-KEM. |
| 17,73-19,97 | ENGAGEMENT + BOUCLE | Et les failles ? Ils gardent le secret. → reboucle sur « OpenAI et Anthropic ont trouvé des failles… » |

Les mots-clés tombent dès la 2e seconde (« ont trouvé des failles » se termine vers 1,8 s).

## 4. Storyboard

| Plan | Durée | Image | Mouvement | Texte à l'écran | Effets | Transition | Son |
|---|---|---|---|---|---|---|---|
| 1 | 4,0 s | Cadenas blanc, pastilles OPENAI (ChatGPT) et ANTHROPIC (Claude) | Pop-in du cadenas, léger balancement | Sous-titres seuls | Fissure rouge tracée sur le mot « failles », flash rouge, secousse | Ouverture directe | Impact grave |
| 2 | 1,7 s | Cadenas fissuré balayé par un faisceau cyan | Le faisceau monte et descend | « IA INÉDITES » | Lueur du faisceau | Zoom punch + glitch RVB | Whoosh |
| 3 | 2,4 s | Gyrophare rouge, faisceaux qui tournent | Rotation | « NSA », « → CRYPTO POST-QUANTIQUE » | Halo | Punch + glitch | Whoosh + impact |
| 4 | 2,9 s | Calendrier « 15 MARS 2027 » et clé « P-256 » | Les deux objets entrent en pop | « CHROME », « ≈ 1 certificat HTTPS sur 4 » | Croix rouge plaquée sur la clé au mot « bannira », secousse | Punch + glitch | Tic + whoosh |
| 5 | 3,3 s | Le cadenas fissuré sort à gauche, un cadenas vert « ML-KEM » tombe | Glissé puis chute avec rebond | « « PAS DE MENACE IMMÉDIATE » » | Secousse à l'arrivée | Punch + glitch | Tic + whoosh |
| 6 | 3,3 s | Téléphone : test de connexion « X25519MLKEM768 ✓ post-quantique » | Le téléphone monte du bas | « TESTE TON NAVIGATEUR », étiquette ILLUSTRATION | Le résultat s'allume en vert sur « ML-KEM » | Punch + glitch | « Pop » |
| 7 | 2,2 s | Cadenas fissuré et gros « ? » jaune | Le « ? » pulse | « MÉTHODES NON PUBLIÉES », « Ta théorie en commentaire ↓ » | — | Reboucle sur le plan 1 | Double « pop » |

En permanence : barre de progression en haut, sous-titres de 4 mots maximum (mot prononcé en jaune), source en bas de chaque plan.

## 5. Production

Régénérer depuis le dépôt :
```bash
python3 audio_opinion.py piper ia_cadenas && python3 audio_opinion.py durations ia_cadenas
python3 make_formats.py ia_cadenas && python3 audio_opinion.py mix ia_cadenas
```
Voix : Piper `fr_FR-siwis-medium` (modèle non versionné, voir README). La prononciation a été contrôlée avec Whisper « small » :
chaque phrase est reconnue.

**À tourner avant publication (fortement conseillé)**
1. Remplacer le plan 6 par une **vraie capture d'écran du téléphone** : ouvrir `pq.cloudflareresearch.com` dans Chrome
   ou Safari (iOS 26+). Sur ordinateur : Chrome › F12 › onglet Sécurité › ligne « Key exchange : X25519MLKEM768 ».
   Hors Wi-Fi d'entreprise : un proxy d'inspection fausse le test.
2. Réenregistrer la voix avec **ta propre voix** (texte de la section 6), en gardant le minutage de la section 3.
   Facultatif : face-cam en incrustation sur les plans 1 et 7.

**Prompts pour une IA vidéo (si tu préfères des plans générés aux animations du dépôt)**
- Plan 1 : « Macro shot of a glowing white metal padlock floating in a dark red-blue studio, a thin red crack spreads across its body, sparks, cinematic, vertical 9:16, 4 s. »
- Plan 2 : « A horizontal cyan laser scan line sweeps up and down over a cracked padlock, digital particles, dark background, vertical 9:16, 2 s. »
- Plan 3 : « Rotating red emergency beacon light in darkness, light beams sweeping the camera, vertical 9:16, 2 s. »
- Plan 5 : « A cracked padlock slides out of frame left, a new green glowing padlock drops in and bounces, clean 3D render, vertical 9:16, 3 s. »
- Les plans 4 et 6 doivent rester réels ou graphiques (date et résultat de test exacts) : ne pas les générer.

## 6. Voix off, prête pour un générateur vocal

> OpenAI et Anthropic ont trouvé des failles… dans une partie du chiffrement d'Internet. En testant leurs IA inédites.
> La NSA demande de changer de serrure. Le 15 mars, Chrome bannira une clé très utilisée.
> Pas de menace immédiate. La nouvelle serrure existe déjà. Ton navigateur l'utilise sûrement. Son nom : ML-KEM.
> Et les failles ? Ils gardent le secret.

Ton : complice, rapide mais posé, sans voix de « breaking news ». Petite pause après « failles », sourire sur « Son nom : ML-KEM ».
Prononcer « ML-KEM » « èm-èl-kèm ».

## 7. Packaging TikTok

**Titres d'accroche (texte de couverture)**
1. « L'IA a trouvé des failles dans le cadenas d'Internet 🔒 »
2. « OpenAI et Anthropic gardent un secret »
3. « Ton navigateur est-il déjà post-quantique ? »

**Description**
> OpenAI et Anthropic ont trouvé des failles dans une partie du chiffrement d'Internet en testant leurs IA inédites 🔒
> Pas de menace immédiate selon eux, et ton navigateur utilise sûrement déjà la nouvelle serrure (ML-KEM).
> Sources : communiqué OpenAI × Anthropic (05/12), NSA (02/12), Google Chrome (03/12).

**Hashtags** : #cybersécurité #intelligenceartificielle #chatgpt #tech #apprendresurtiktok

**Commentaire épinglé**
> Fais le test : ouvre pq.cloudflareresearch.com sur ton tel et dis-moi ce que tu obtiens 👇
> Et selon toi, quel chiffrement est touché ? (Indice : Chrome lâche la clé P-256 le 15 mars… mais rien n'est confirmé.)

## 8. Contrôle qualité

Comparaison avec les meilleurs comptes tech et cyber français en vidéo courte : un humain face caméra ou une voix
reconnaissable, une vraie capture de la source ou de la démonstration, une seule idée, un « et toi ? » concret.

| Critère | Fichier livré (voix de synthèse, démo illustrée) | Après les 2 tournages de la section 5 |
|---|---|---|
| Puissance de l'accroche | 15/20 | 16/20 |
| Rétention estimée | 13/20 | 15/20 |
| Potentiel de partage | 12/15 | 13/15 |
| Potentiel de commentaires | 12/15 | 13/15 |
| Compréhension immédiate | 12/15 | 13/15 |
| Pertinence de la tendance | 15/15 | 15/15 |
| **Total** | **79/100** | **85/100 (estimation)** |

Verdict : la version 1 (titres géants, « ALERTE / ONDE DE CHOC / LE PIRE ARRIVE », formule « deux IA ont trouvé »)
a été jetée : c'était un diaporama de texte, catastrophiste, avec une attribution inexacte.
La version 2 corrige le fond : chaque phrase est sourcée, il y a une démonstration, aucune dramatisation.
Elle reste sous 85/100 tant que la voix est synthétique et que la démo est une illustration.
**Ne pas publier le fichier en l'état** : fais les deux tournages de la section 5, puis publie.
