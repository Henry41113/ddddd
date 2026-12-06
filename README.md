# Vidéo TikTok « 5 astuces de productivité »

Vidéo verticale 1080x1920, 30 s, 30 fps, sans son : `video/5_astuces.mp4`.

## Régénérer

Prérequis : Python 3, `ffmpeg`.

```bash
pip install -r requirements.txt
python3 make_video.py
```

Les textes, couleurs et durées se modifient en tête de `make_video.py` (`TIPS`, `HOOK_*`, `OUTRO_TEXT`, `INTRO`/`TIP`/`OUTRO`).

# Vidéo TikTok « 5 secrets de GTA 6 »

Vidéo verticale 1080x1920, 20 s, sans son : `video/gta6_5_secrets.mp4`.
Format : accroche en 1 s, compte à rebours 5 → 1, appel aux commentaires.

```bash
python3 make_gta6_video.py
```
