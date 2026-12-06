#!/usr/bin/env python3
"""Couvertures TikTok : place la meilleure image de chaque vidéo en toute première image.

Quand on publie via une API (vidIQ), TikTok prend la 1re image comme couverture. Or nos vidéos
s'ouvrent sur un flash de transition. Ce script copie l'image « héros » (titre lisible, centré
dans la zone 3:4 de la grille du profil) sur les 4 premières images (0,13 s, imperceptible).

Entrée : video/voix/*.mp4   Sortie : video/publication/*.mp4 (+ couvertures/*.png pour contrôle)
"""
import os
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC, OUT, COV = (os.path.join(ROOT, p) for p in ("video/voix", "video/publication", "video/publication/couvertures"))

# vidéo -> instant (s) de l'image héros
HERO = {
    "face_a_face": 1.6, "flash_record": 2.6, "flash_pc": 2.4, "flash_witcher": 2.6, "vrai_faux": 1.5,
    "classement": 11.2, "pronostic": 5.0, "evolution_prix": 11.6, "chiffres_fous": 1.3,
    "gta6_5_secrets": 1.4, "5_astuces": 2.5,
}
COVER_SECONDS = 4 / 30


def main():
    os.makedirs(COV, exist_ok=True)
    for name, t in HERO.items():
        src = os.path.join(SRC, f"{name}.mp4")
        png = os.path.join(COV, f"{name}.png")
        out = os.path.join(OUT, f"{name}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", src, "-frames:v", "1", png],
                       check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-loop", "1", "-i", png,
                        "-filter_complex", f"[0:v][1:v]overlay=0:0:enable='lt(t,{COVER_SECONDS:.4f})':shortest=1[v]",
                        "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                        "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out], check=True)
        print("ok", name)


if __name__ == "__main__":
    main()
