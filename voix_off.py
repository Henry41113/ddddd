#!/usr/bin/env python3
"""Voix off des vidéos : textes calés sur les scènes + mixage dans les MP4.

1. Les textes (instant de départ en secondes, phrase) sont définis dans SCRIPTS.
2. L'audio de chaque phrase est généré en une fois (vidIQ, voix « Victoria », française)
   et ses fichiers MP3 sont rangés dans audio/voix/<vidéo>_<n>.mp3.
3. python3 voix_off.py mixe chaque phrase à son instant (accélérée si elle déborde sur la
   suivante) et écrit video/voix/<vidéo>.mp4. Les versions sans voix restent intactes.

Dans TikTok, ajoute la musique à volume bas (10-20 %) pour garder la voix lisible.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(ROOT, "audio", "voix")
OUT_DIR = os.path.join(ROOT, "video", "voix")
MAX_TEMPO = 1.3  # accélération maximale d'une phrase trop longue pour sa scène

# vidéo (chemin relatif) -> [(départ en s, phrase)]
SCRIPTS = {
    "video/gta6_5_secrets.mp4": [
        (0.0, "Cinq secrets pour devenir riche !"),
        (1.6, "Menace le caissier : il lâche le code du coffre."),
        (4.9, "Coffre caché : le code est sur les cartes postales."),
        (8.2, "L'énigme des crabes : Cleaves, puis zéro zéro sept deux."),
        (11.5, "Au bowling, tape direct zéro trois zéro zéro."),
        (14.8, "Et le meilleur : deux voitures, un seul trajet !"),
        (18.1, "Tu en connaissais combien ?"),
    ],
    "video/formats/flash_record.mp4": [
        (0.15, "3,79 milliards de dollars en un seul jour : le plus gros lancement de l'histoire du "
               "divertissement."),
    ],
    "video/formats/flash_pc.mp4": [
        (0.15, "GTA 6 sur PC ? Pas encore : Rockstar n'a rien annoncé. Méfie-toi des fausses versions PC."),
    ],
    "video/formats/flash_witcher.mp4": [
        (0.15, "The Witcher 4 aux Game Awards ? Keighley et CD Projekt Red l'ont teasé. "
               "Rendez-vous le 10 décembre !"),
    ],
    # versions « _long » (make_formats.py) : scènes allongées pour laisser parler la voix
    "video/formats/vrai_faux_long.mp4": [
        (0.0, "Vrai ou faux, spécial GTA 6 !"),
        (2.3, "GTA 6 Online est déjà dispo ?"),
        (4.8, "Faux ! Aucun mode online annoncé."),
        (7.3, "Pas de fléchettes dans GTA 6 ?"),
        (9.8, "Vrai ! Rockstar a manqué de temps."),
        (12.3, "En un jour, GTA 6 bat le film de l'année ?"),
        (14.8, "Vrai ! 3,79 milliards contre 2,5."),
        (17.3, "Ton score ?"),
    ],
    "video/formats/face_a_face_long.mp4": [
        (0.0, "GTA 5 contre GTA 6 !"),
        (2.2, "Premier jour : point GTA 6."),
        (5.2, "Le prix : point GTA 5."),
        (8.2, "Metacritic : point GTA 6."),
        (11.2, "L'attente : point GTA 5."),
        (14.2, "Les ventes : point GTA 5."),
        (17.2, "Mais avec l'inflation… point GTA 6 !"),
        (20.2, "Égalité ! Team 5 ou team 6 ?"),
    ],
    "video/formats/classement.mp4": [
        (0.0, "Les plus gros premiers jours de l'histoire du jeu vidéo."),
        (3.6, "Call of Duty domine… jusqu'à GTA 5."),
        (7.5, "Et GTA 6 : 3,8 milliards !"),
        (9.3, "Trois fois plus que GTA 5."),
    ],
    "video/formats/pronostic.mp4": [
        (0.0, "Qui sera le jeu de l'année aux Game Awards ?"),
        (4.0, "Commente ton numéro. Verdict dans la nuit du 10 au 11 décembre."),
    ],
    "video/formats/evolution_prix.mp4": [
        (0.0, "Le prix de chaque GTA, en dollars d'aujourd'hui."),
        (4.3, "Les anciens GTA : entre 86 et 95 dollars."),
        (8.5, "Et GTA 6 ? 80 dollars."),
        (10.1, "Le moins cher de tous !"),
    ],
    "video/formats/chiffres_fous.mp4": [
        (0.0, "5 chiffres fous sur GTA 6 !"),
        (1.5, "15 000 répliques pour un seul personnage."),
        (3.9, "165 000 albums en une semaine."),
        (6.3, "32 millions et demi vendus avant la sortie."),
        (8.7, "17 heures de jeu par joueur, en 4 jours."),
        (11.1, "683 millions d'heures : 78 000 ans !"),
        (13.5, "Lequel t'a choqué ?"),
    ],
    "video/5_astuces.mp4": [
        (0.0, "5 astuces pour être plus productif."),
        (3.0, "Un : si ça prend moins de deux minutes, fais-le tout de suite."),
        (8.0, "Deux : 25 minutes de focus, 5 minutes de pause."),
        (13.0, "Trois : une seule tâche à la fois."),
        (18.0, "Quatre : ton téléphone, hors de vue."),
        (23.0, "Cinq : planifie demain dès ce soir."),
        (28.0, "Abonne-toi pour plus d'astuces !"),
    ],
}


def name_of(video):
    """Nom de la vidéo publiée (« vrai_faux_long » -> « vrai_faux »)."""
    return os.path.splitext(os.path.basename(video))[0].removesuffix("_long")


def all_lines():
    """Toutes les phrases dans l'ordre, avec le fichier audio attendu pour chacune."""
    out = []
    for video, lines in SCRIPTS.items():
        for n, (_, text) in enumerate(lines):
            out.append((os.path.join(AUDIO_DIR, f"{name_of(video)}_{n}.mp3"), text))
    return out


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def plan(video):
    """Calcule pour chaque phrase son instant réel et son accélération éventuelle."""
    lines = SCRIPTS[video]
    total = duration(os.path.join(ROOT, video))
    placed, cursor = [], 0.0
    for n, (start, _) in enumerate(lines):
        path = os.path.join(AUDIO_DIR, f"{name_of(video)}_{n}.mp3")
        d = duration(path)
        t0 = max(start, cursor)
        nxt = lines[n + 1][0] if n + 1 < len(lines) else max(total - 0.1, t0 + d + 0.4)
        window = max(0.3, nxt - t0 - 0.05)
        tempo = min(MAX_TEMPO, max(1.0, d / window))
        placed.append((path, t0, tempo))
        cursor = t0 + d / tempo + 0.05
    end = max(total, cursor + 0.35)  # si la voix déborde, on fige la dernière image
    return placed, end


def mix(video):
    placed, total = plan(video)
    extra = total - duration(os.path.join(ROOT, video))
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, name_of(video) + ".mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(ROOT, video)]
    filters, labels = [], []
    for k, (path, t0, tempo) in enumerate(placed):
        cmd += ["-i", path]
        ms = int(t0 * 1000)
        f = f"[{k + 1}:a]aresample=44100"
        if tempo > 1.001:
            f += f",atempo={tempo:.3f}"
        f += f",adelay={ms}|{ms}[a{k}]"
        filters.append(f)
        labels.append(f"[a{k}]")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,"
                   f"loudnorm=I=-14:TP=-1.5,apad,atrim=0:{total:.3f}[aout]")
    if extra > 0.01:
        filters.append(f"[0:v]tpad=stop_mode=clone:stop_duration={extra:.3f}[vout]")
        vmap, vcodec = "[vout]", ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]
    else:
        vmap, vcodec = "0:v", ["-c:v", "copy"]
    cmd += ["-filter_complex", ";".join(filters), "-map", vmap, "-map", "[aout]", *vcodec,
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    worst = max(t for _, _, t in placed)
    print(f"{os.path.basename(out)} : {len(placed)} phrases, accélération max ×{worst:.2f}, "
          f"durée {total:.1f} s" + (f" (+{extra:.1f} s figés)" if extra > 0.01 else ""))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--lines":
        print(json.dumps([t for _, t in all_lines()], ensure_ascii=False))
        sys.exit()
    for v in SCRIPTS:
        mix(v)
