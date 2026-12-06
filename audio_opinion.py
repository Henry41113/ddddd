#!/usr/bin/env python3
"""Audio de la vidéo « Opinion impopulaire » : bruitages synthétisés + voix off optionnelle.

Étapes :
  python3 audio_opinion.py piper       # voix gratuite locale (Piper, voix « siwis ») -> audio/opinion/line_*.mp3
  python3 audio_opinion.py durations   # si audio/opinion/line_0..7.mp3 existent : cale les scènes sur la voix
  python3 make_formats.py opinion_goty  # rend la vidéo avec ces durées
  python3 audio_opinion.py mix          # bruitages (+ voix) + couverture -> video/publication/opinion_goty.mp4

Sans fichiers de voix, la vidéo sort avec les seuls bruitages (à compléter par une musique TikTok).
Les bruitages sont générés par ffmpeg (aucun son externe, donc aucun problème de droits).
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ADIR = os.path.join(ROOT, "audio", "opinion")
SRC = os.path.join(ROOT, "video", "formats", "opinion_goty.mp4")
OUT = os.path.join(ROOT, "video", "publication", "opinion_goty.mp4")
N_LINES = 8
PAD = 0.35          # respiration après chaque phrase
MIN_SCENE = 1.4     # durée minimale d'une scène (lecture)
HERO_T = 2.3        # image de couverture (accroche entièrement affichée)

# Texte de la voix off : une phrase par scène, tutoiement comme à l'écran, « en ligne » plutôt que « online ».
LINES = [  # orthographe phonétique pour la synthèse vocale (le texte à l'écran reste normal)
    "Opinion impopulaire : Jé Té A six ne mérite pas d'être jeu de l'année.",
    "Je vais te le prouver.",
    "Un : trente images par seconde. Même sur Pé Èsse 5 Pro. En 2026.",
    "Deux : impossible de rejouer une mission. Jé Té A cinq le faisait dès 2013.",
    "Trois. Pas de version PC, pas de mode en ligne.",
    "Et Rockstar l'avoue : pas eu le temps de faire les fléchettes. Après treize années d'attente.",
    "Mon jeu de l'année, c'est Rézidènte Ivil Réquiem.",
    "Prouve-moi que j'ai tort en commentaire.",
]
PIPER_MODEL = os.path.join(ADIR, "piper", "fr_FR-siwis-medium.onnx")  # rhasspy/piper-voices (Hugging Face)
PIPER_SPEED = 0.9   # length_scale < 1 = débit plus rapide, plus « TikTok »

SFX = {  # nom -> expression aevalsrc (mono, 44,1 kHz) et durée
    "whoosh": None,  # bruit rose filtré, construit à part
    "boom": ("0.9*sin(2*PI*t*(70-40*t))*exp(-3.5*t)+0.25*sin(2*PI*t*140)*exp(-9*t)", 1.1),
    "hit": ("0.8*sin(2*PI*t*(190-60*t))*exp(-16*t)", 0.35),
    "pop": ("0.6*sin(2*PI*t*880)*exp(-11*t)+0.3*sin(2*PI*t*1320)*exp(-14*t)", 0.4),
}
GAIN_DB = {"whoosh": -20, "boom": -7, "hit": -11, "pop": -17}


def run(cmd):
    subprocess.run(cmd, check=True)


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def line_path(i):
    return os.path.join(ADIR, f"line_{i}.mp3")


def have_voice():
    return all(os.path.exists(line_path(i)) for i in range(N_LINES))


def make_sfx():
    os.makedirs(ADIR, exist_ok=True)
    w = os.path.join(ADIR, "sfx_whoosh.wav")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anoisesrc=d=0.5:c=pink:a=0.9:r=44100",
         "-af", "bandpass=f=900:width_type=o:w=1.6,afade=t=in:d=0.28,afade=t=out:st=0.28:d=0.22,volume=2.2",
         "-ac", "1", w])
    for name, spec in SFX.items():
        if spec is None:
            continue
        expr, d = spec
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=44100:d={d}",
             "-ac", "1", os.path.join(ADIR, f"sfx_{name}.wav")])


def scene_starts():
    import make_formats  # noqa: E402  (lit audio/opinion/durations.json s'il existe)
    starts, total = make_formats.op_starts()
    return starts, total


def cmd_piper():
    """Synthétise chaque phrase avec Piper, puis nettoie : silences retirés, voix compressée et éclaircie."""
    if not os.path.exists(PIPER_MODEL):
        sys.exit("Modèle Piper manquant : télécharger fr_FR-siwis-medium.onnx (+ .json) dans audio/opinion/piper/")
    os.makedirs(ADIR, exist_ok=True)
    raw = os.path.join(ADIR, "piper_raw.wav")
    clean = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "highpass=f=90,equalizer=f=3200:t=q:w=1.2:g=3,"
             "acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=2")
    for i, text in enumerate(LINES):
        run([sys.executable, "-m", "piper", "-m", PIPER_MODEL, "--length-scale", str(PIPER_SPEED),
             "-f", raw, "--", text])
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", clean, "-ar", "44100",
             "-c:a", "libmp3lame", "-q:a", "2", line_path(i)])
        print(f"phrase {i} : {duration(line_path(i)):.2f} s  {text}")
    os.remove(raw)


def cmd_durations():
    if not have_voice():
        sys.exit("Fichiers de voix manquants : audio/opinion/line_0.mp3 à line_7.mp3")
    scenes, lines = [], []
    for i in range(N_LINES):
        d = duration(line_path(i))
        lines.append(round(d, 3))
        scenes.append(round(max(MIN_SCENE, d + PAD), 3))
    scenes[-1] = round(scenes[-1] + 0.6, 3)  # laisser l'appel au débat respirer
    with open(os.path.join(ADIR, "durations.json"), "w") as f:
        json.dump({"scenes": scenes, "lines": lines}, f, indent=1)
    print("Scènes calées sur la voix :", scenes, "total", round(sum(scenes), 2), "s")


def cmd_mix():
    make_sfx()
    starts, total = scene_starts()
    events = [("boom", starts[0]), ("whoosh", starts[1]), ("whoosh", starts[2]), ("boom", starts[2] + 0.1)]
    for i in range(2, 6):
        events.append(("hit", starts[i] + 0.05))
        if i > 2:
            events.append(("whoosh", starts[i]))
    events += [("whoosh", starts[6]), ("boom", starts[6]), ("whoosh", starts[7]),
               ("pop", starts[7] + 0.3), ("pop", starts[7] + 0.4)]
    inputs, filters, labels = ["-i", SRC], [], []
    k = 1
    for name, t0 in events:
        inputs += ["-i", os.path.join(ADIR, f"sfx_{name}.wav")]
        ms = int(t0 * 1000)
        gain = GAIN_DB[name] - (5 if have_voice() else 0)  # bruitages plus discrets sous la voix
        filters.append(f"[{k}:a]volume={gain}dB,adelay={ms}|{ms}[s{k}]")
        labels.append(f"[s{k}]")
        k += 1
    voice = have_voice()
    if voice:
        for i in range(N_LINES):
            inputs += ["-i", line_path(i)]
            ms = int((starts[i] + 0.05) * 1000)
            filters.append(f"[{k}:a]aresample=44100,adelay={ms}|{ms}[v{k}]")
            labels.append(f"[v{k}]")
            k += 1
    vtotal = duration(SRC)
    post = "loudnorm=I=-14:TP=-1.5" if voice else "alimiter=limit=0.89"
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,{post},apad,"
                   f"atrim=0:{vtotal:.3f}[aout]")
    hero = os.path.join(ADIR, "cover.png")
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(HERO_T), "-i", SRC, "-frames:v", "1", hero])
    inputs += ["-loop", "1", "-i", hero]
    filters.append(f"[0:v][{k}:v]overlay=0:0:enable='lt(t,0.1334)':shortest=1[vout]")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filters),
         "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", OUT])
    print(f"OK -> {OUT} ({'voix + ' if voice else ''}bruitages, {vtotal:.1f} s)")


if __name__ == "__main__":
    {"piper": cmd_piper, "durations": cmd_durations, "mix": cmd_mix}[sys.argv[1] if len(sys.argv) > 1 else "mix"]()
