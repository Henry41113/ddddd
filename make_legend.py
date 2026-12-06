#!/usr/bin/env python3
"""« 3 théories sur le fou rire de Guillaume Pley » : montage d'un extrait de l'interview LEGEND
de Sylvain Durif (fichier fourni par l'utilisateur, qui en assume la publication).

On ne garde que l'image de l'interview (bande 16:9 au centre de la republication), sans le texte ni
le filigrane du compte qui l'a republiée. Habillage maison : fond flou, titres, sous-titres tirés de
la transcription (Whisper), barre de progression, « Extrait : LEGEND » en permanence, voix Piper
avant chaque théorie (image figée pendant qu'elle parle), whoosh entre les plans.

    python3 make_legend.py <extrait.mp4>   ->  video/publication/durif_legend.mp4
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ADIR = os.path.join(ROOT, "audio", "durif_legend")
OUT = os.path.join(ROOT, "video", "publication", "durif_legend.mp4")
PIPER = os.path.join(ROOT, "audio", "opinion", "piper", "fr_FR-siwis-medium.onnx")
WHOOSH = os.path.join(ROOT, "audio", "opinion", "sfx_whoosh.wav")
BLACK_IT = "/usr/share/fonts/opentype/inter/InterDisplay-BlackItalic.otf"
BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
BAND = "crop=480:270:48:376"          # l'image de l'interview dans la republication 576x1024
FG_Y = 656                             # plan 1080x608 centré verticalement

# voix off (orthographe phonétique pour Piper)
VOICE = {
    "hook": "Pourquoi Guillaume Plé n'arrive plus à respirer ? Trois théories.",
    "t1": "Théorie numéro un : la lumière blanche.",
    "t2": "Théorie numéro deux : les vaisseaux dorés.",
    "t3": "Théorie numéro trois : la dé-èsse à quatre doigts.",
    "twist": "Et sa théorie à lui ?",
    "cta": "Toi, c'est laquelle ? Un, deux, ou trois ?",
}

# (clé de voix, début, fin dans l'extrait, voix sur image figée ?, gain du son d'origine en dB,
#  titre, sous-titres [(début, fin, texte)] en temps de l'extrait)
SEGMENTS = [
    ("hook", 48.0, 52.6, False, -9, "POURQUOI IL N'ARRIVE|PLUS À RESPIRER ?", []),
    ("t1", 84.50, 88.00, True, 0, "THÉORIE 1|LA LUMIÈRE BLANCHE",
     [(84.54, 86.80, "« L'apparition de cette lumière blanche »"),
      (86.80, 88.00, "« avec du bleuté à l'intérieur »")]),
    ("t2", 29.45, 37.30, True, 0, "THÉORIE 2|LES VAISSEAUX DORÉS",
     [(29.50, 31.36, "« Les vaisseaux dorés… »"),
      (31.36, 34.20, "« …déjà apparus au lac Titicaca »"),
      (34.20, 37.30, "« il y a quelques dizaines de milliers d'années »")]),
    ("t3", 37.40, 44.60, True, 0, "THÉORIE 3|LA DÉESSE À 4 DOIGTS",
     [(37.45, 39.10, "« une déesse qui s'appelle Oriana… »"),
      (39.10, 40.60, "« …une déesse à quatre doigts. »"),
      (40.60, 44.60, "(fou rire)")]),
    ("twist", 22.00, 26.85, True, 0, "SA THÉORIE|À LUI",
     [(22.06, 24.20, "« Je sais que ça paraît tellement incroyable »"),
      (24.20, 26.85, "« que ça peut déclencher des fous rires »")]),
    ("cta", 52.60, 56.60, False, -9, "LAQUELLE T'A|FAIT CRAQUER ?", []),
]


def run(cmd):
    subprocess.run(cmd, check=True)


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def voices():
    os.makedirs(ADIR, exist_ok=True)
    clean = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "highpass=f=90,equalizer=f=3200:t=q:w=1.2:g=3,"
             "acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=2")
    raw = os.path.join(ADIR, "raw.wav")
    for key, text in VOICE.items():
        out = os.path.join(ADIR, f"{key}.mp3")
        if os.path.exists(out):
            continue
        subprocess.run([sys.executable, "-m", "piper", "-m", PIPER, "--length-scale", "0.9", "-f", raw, "--", text],
                       check=True, stdin=subprocess.DEVNULL)
        run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", raw, "-af", clean, "-ar", "44100",
             "-c:a", "libmp3lame", "-q:a", "2", out])
    if os.path.exists(raw):
        os.remove(raw)
    return {k: duration(os.path.join(ADIR, f"{k}.mp3")) for k in VOICE}


def textfile(name, text):
    p = os.path.join(ADIR, f"txt_{name}.txt")
    with open(p, "w") as f:
        f.write(text)
    return p


def dt(name, text, font, size, y, t0, t1, color="white", border=None, shadow=None):
    b = border or max(4, size // 11)
    s = f":shadowcolor={shadow}:shadowx={size // 14}:shadowy={size // 14}" if shadow else ""
    return (f"drawtext=fontfile={font}:textfile={textfile(name, text)}:fontsize={size}:fontcolor={color}"
            f":x=(w-text_w)/2:y={y}:borderw={b}:bordercolor=black{s}:enable='between(t,{t0:.3f},{t1:.3f})'")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = sys.argv[1]
    vd = voices()
    filters, vlabels, alabels, draws, voice_at, cuts = [], [], [], [], [], []
    t = 0.0
    for i, (key, a, b, freeze, gain, title, subs) in enumerate(SEGMENTS):
        clip = b - a
        hold = vd[key] + 0.25 if freeze else 0.0
        seg = hold + clip
        if not freeze:  # la voix parle par-dessus l'image qui bouge : allonger le plan si besoin
            clip = max(clip, vd[key] + 0.4)
            b = a + clip
            seg = clip
        v = (f"[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS,{BAND},setsar=1"
             + (f",tpad=start_duration={hold:.3f}:start_mode=clone" if freeze else "") + f"[v{i}]")
        au = (f"[0:a]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,volume={gain}dB"
              + (f",adelay={int(hold * 1000)}|{int(hold * 1000)}" if freeze else "")
              + f",apad,atrim=0:{seg:.3f}[a{i}]")
        filters += [v, au]
        vlabels.append(f"[v{i}][a{i}]")
        voice_at.append((key, t + 0.05))
        if i:
            cuts.append(t)
        lines = title.split("|")
        draws.append(dt(f"title{i}a", lines[0], BLACK_IT, 92, 330, t, t + seg, "white", 8, "0xFF2E88"))
        draws.append(dt(f"title{i}b", lines[1], BLACK_IT, 104 if i in (0, len(SEGMENTS) - 1) else 92, 450, t, t + seg,
                        "0xFFDE28" if 0 < i < len(SEGMENTS) - 1 else "white", 8, "0x28E1FF"))
        for k, (s0, s1, txt) in enumerate(subs):
            off = t + hold - a
            draws.append(dt(f"sub{i}_{k}", txt, BOLD, 46, 1360, s0 + off, s1 + off, "white", 5))
        t += seg
    total = t
    filters.append("".join(vlabels) + f"concat=n={len(SEGMENTS)}:v=1:a=1[cv][ca]")
    filters.append("[cv]split=2[f0][b0]")
    filters.append("[b0]scale=-2:1920,crop=1080:1920,boxblur=30:3,eq=brightness=-0.18:saturation=1.2[bg]")
    filters.append("[f0]scale=1080:608:flags=lanczos,unsharp=5:5:0.9:3:3:0,"
                   "eq=contrast=1.06:saturation=1.12[fg]")
    bar = (f"drawbox=x=70:y=200:w=850:h=12:color=white@0.25:t=fill,"
           f"drawbox=x=70:y=200:w='850*t/{total:.3f}':h=12:color=0xFF2E88@1:t=fill")
    flashes = ",".join(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.45:t=fill:enable='between(t,{c:.3f},{c + 0.06:.3f})'"
                       for c in cuts)
    tag = dt("tag", "3 THÉORIES", BLACK_IT, 110, 1380, 0, vd["hook"] + 1.2, "0xFFDE28", 9, "0xFF2E88")
    src_lbl = dt("src", "Extrait : LEGEND (Guillaume Pley)", BOLD, 34, FG_Y + 608 + 14, 0, total, "white@0.85", 3)
    filters.append(f"[bg][fg]overlay=0:{FG_Y},{bar},{flashes},"
                   + ",".join(draws) + f",{tag},{src_lbl}[vout]")
    # son : extrait + voix + whoosh
    inputs = ["-i", src]
    mix, k = ["[ca]"], 1
    for key, at in voice_at:
        inputs += ["-i", os.path.join(ADIR, f"{key}.mp3")]
        ms = int(at * 1000)
        filters.append(f"[{k}:a]aresample=48000,volume=2dB,adelay={ms}|{ms}[vo{k}]")
        mix.append(f"[vo{k}]")
        k += 1
    for c in cuts:
        inputs += ["-i", WHOOSH]
        ms = int(c * 1000)
        filters.append(f"[{k}:a]aresample=48000,volume=-14dB,adelay={ms}|{ms}[w{k}]")
        mix.append(f"[w{k}]")
        k += 1
    filters.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0,loudnorm=I=-14:TP=-1.5,"
                   f"atrim=0:{total:.3f}[aout]")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filters),
         "-map", "[vout]", "-map", "[aout]", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", OUT])
    print(f"OK -> {OUT} ({total:.1f} s)")


if __name__ == "__main__":
    main()
