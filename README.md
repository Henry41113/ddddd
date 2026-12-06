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
