"""Montage du « tuto absurde » : plans AnimateDiff, voix, musique synthétisée, sous-titres mot à mot.

    python3 production/tuto_absurde/montage.py music     # musique « tuto » + bruitages (synthèse, sans droits)
    python3 production/tuto_absurde/montage.py render    # -> video/publication/tuto_absurde.mp4

Le plan retenu pour chaque scène est dans TAKES (nom de fichier dans video/tuto_absurde/clips/).
"""
import json, os, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
A = os.path.join(ROOT, "audio", "tuto_absurde")
V = os.path.join(ROOT, "video", "tuto_absurde")
CLIPS = os.path.join(V, "clips")
OUT = os.path.join(ROOT, "video", "publication", "tuto_absurde.mp4")
SR = 44100
FPS = 30
W, H = 1080, 1920

TAKES = {s: f"{s}_42.mp4" for s in ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8"]}
TAKES.update(json.load(open(os.path.join(V, "takes.json")))) if os.path.exists(os.path.join(V, "takes.json")) else None

# étiquettes (3 mots max) : (ligne de voix, texte, style)
LABELS = [(0, "TUTO", "chip"), (2, "ÉTAPE 1", "chip"), (4, "JAMAIS LE MARDI", "stamp"), (5, "ÉTAPE 2", "chip")]


def run(cmd):
    subprocess.run(cmd, check=True)


def dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                       capture_output=True, text=True, check=True)
    return float(r.stdout)


# ---------------------------------------------------------------- musique et bruitages
def pluck(freq, d, decay=0.996):
    """Corde pincée (Karplus-Strong) : timbre proche d'un ukulélé."""
    n = int(SR / freq)
    rng = np.random.default_rng(int(freq * 10))
    buf = rng.uniform(-1, 1, n)
    out = np.zeros(int(d * SR))
    for i in range(len(out)):
        out[i] = buf[i % n]
        buf[i % n] = decay * 0.5 * (buf[i % n] + buf[(i + 1) % n])
    return out * np.linspace(1, 0.6, len(out))


def music(total):
    """Boucle guillerette à 104 BPM (do-sol-la mineur-fa), arpèges pincés + basse douce."""
    bpm, beat = 104, 60 / 104
    chords = [[261.6, 329.6, 392.0], [246.9, 293.7, 392.0], [220.0, 261.6, 329.6], [220.0, 261.6, 349.2]]
    bass = [130.8, 98.0, 110.0, 87.3]
    out = np.zeros(int((total + 2) * SR))
    t, k = 0.0, 0
    cache = {}
    while t < total:
        ch, b = chords[k % 4], bass[k % 4]
        pattern = [0, 1, 2, 1, 0, 2, 1, 2]  # croches
        for j, idx in enumerate(pattern):
            f = ch[idx] * (2 if j in (2, 5) else 1)
            key = round(f, 1)
            if key not in cache:
                cache[key] = pluck(f, 0.9)
            s = int((t + j * beat / 2) * SR)
            seg = cache[key][: len(out) - s]
            out[s:s + len(seg)] += 0.22 * seg
        for j in (0, 2):
            s = int((t + j * beat) * SR)
            tt = np.arange(int(0.5 * SR)) / SR
            seg = (0.35 * np.sin(2 * np.pi * b * tt) * np.exp(-5 * tt))[: len(out) - s]
            out[s:s + len(seg)] += seg
        t += 4 * beat
        k += 1
    return out[: int(total * SR)]


def tone(expr_fn, d):
    t = np.arange(int(d * SR)) / SR
    return expr_fn(t)


def cmd_music():
    lines = json.load(open(os.path.join(A, "lines.json")))
    cat = lines[8]["start"]  # la musique s'arrête net sur le chat
    m = music(cat + 0.6)
    # « disque qui ralentit » : on ré-échantillonne les 0,6 dernières secondes de plus en plus lentement
    tail = int(0.6 * SR)
    head, end = m[:-tail], m[-tail:]
    pos = np.cumsum(np.linspace(1.0, 0.05, tail))
    pos = pos[pos < len(end) - 1]
    end = np.interp(pos, np.arange(len(end)), end) * np.linspace(1, 0, len(pos))
    m = np.concatenate([head, end])
    np.save(os.path.join(A, "music.npy"), m.astype(np.float32))
    sfx = {
        "pop": tone(lambda t: 0.6 * np.sin(2 * np.pi * 880 * t) * np.exp(-11 * t), 0.35),
        "stamp": tone(lambda t: 0.9 * np.sin(2 * np.pi * t * (160 - 80 * t)) * np.exp(-14 * t)
                      + 0.3 * np.random.default_rng(1).uniform(-1, 1, len(t)) * np.exp(-30 * t), 0.4),
        "ding": tone(lambda t: 0.5 * (np.sin(2 * np.pi * 1318.5 * t) + 0.5 * np.sin(2 * np.pi * 1975.5 * t))
                     * np.exp(-4 * t), 1.2),
        "drone": tone(lambda t: 0.25 * np.sin(2 * np.pi * 55 * t) * np.minimum(1, t / 0.6)
                      * (1 + 0.3 * np.sin(2 * np.pi * 5 * t)), 4.0),
    }
    np.savez(os.path.join(A, "sfx.npz"), **sfx)
    print("musique", round(len(m) / SR, 2), "s, arrêt à", round(cat, 2))


def mix(total):
    import soundfile as sf, librosa
    lines = json.load(open(os.path.join(A, "lines.json")))
    voice, _ = librosa.load(os.path.join(A, "voix.wav"), sr=SR)
    out = np.zeros(int(total * SR) + SR)
    out[:len(voice)] += voice * 1.0
    m = np.load(os.path.join(A, "music.npy"))
    out[:len(m)] += m * 10 ** (-17 / 20) / max(1e-6, np.abs(m).max())
    sfx = np.load(os.path.join(A, "sfx.npz"))

    def put(name, at, db):
        s = sfx[name] * 10 ** (db / 20)
        i = int(at * SR)
        out[i:i + len(s)] += s[: len(out) - i]

    for li, _, style in LABELS:
        put("stamp" if style == "stamp" else "pop", lines[li]["start"] - 0.05, -10 if style == "stamp" else -16)
    put("ding", lines[7]["start"] + 0.35, -18)
    put("drone", lines[8]["start"] + 0.2, -12)
    out = out[: int(total * SR)]
    tmp = os.path.join(A, "mix_raw.wav")
    sf.write(tmp, out, SR)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "44100",
         os.path.join(A, "mix.wav")])


# ---------------------------------------------------------------- image
def shot_times(lines, total):
    starts = {}
    for i, l in enumerate(lines):
        starts.setdefault(l["shot"], 0.0 if i == 0 else round(l["start"] - 0.08, 3))
    order = list(starts)
    return [(s, starts[s], starts[order[k + 1]] if k + 1 < len(order) else total) for k, s in enumerate(order)]


def make_segment(shot, d, idx):
    """Plan de 2 s à 8 i/s -> durée d à 30 i/s : ralenti léger, interpolation, aller-retour si besoin,
    recadrage 9:16, montée en 1080x1920 et lente poussée de caméra."""
    src = os.path.join(CLIPS, TAKES[shot])
    slow = min(d / 2.0, 1.6)
    fwd = os.path.join(V, f"seg_{idx}_fwd.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf",
         f"setpts={slow:.3f}*PTS,minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,"
         f"crop=432:768,scale={W}:{H}:flags=lanczos,unsharp=5:5:0.6",
         "-an", "-c:v", "libx264", "-crf", "14", "-preset", "fast", fwd])
    src2 = fwd
    if dur(fwd) < d:
        pp = os.path.join(V, f"seg_{idx}_pp.mp4")
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", fwd, "-filter_complex",
             "[0]split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1[v]", "-map", "[v]",
             "-c:v", "libx264", "-crf", "14", "-preset", "fast", pp])
        src2 = pp
    out = os.path.join(V, f"seg_{idx}.mp4")
    n = int(round(d * FPS))
    # poussée de caméra : (zoom final, cible x, cible y) en fraction de l'image
    zoom, cx, cy = {"s8": (0.14, 0.5, 0.4),     # le chat : poussée plus forte, la tension monte
                    "s3": (0.45, 0.28, 0.72),   # vers la manche gauche
                    }.get(shot, (0.06, 0.5, 0.5))
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src2, "-vf",
         f"tpad=stop_mode=clone:stop_duration=5,trim=end_frame={n},"
         f"zoompan=z='1+{zoom}*on/{n}':x='max(0,min(iw-iw/zoom,iw*{cx}-iw/zoom/2))':"
         f"y='max(0,min(ih-ih/zoom,ih*{cy}-ih/zoom/2))':d=1:s={W}x{H}:fps={FPS},"
         + ("eq=saturation=0.85:contrast=1.12:brightness=-0.08,vignette=PI/3.2," if shot == "s8" else
          "eq=saturation=1.05:contrast=1.03,") + "noise=alls=4:allf=t,setsar=1",
         "-frames:v", str(n), "-an", "-c:v", "libx264", "-crf", "14", "-preset", "fast", out])
    return out


def ass_time(t):
    t = max(0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def make_ass(lines, words, total):
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Inter Display,70,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,5,2,2,80,80,560,1
Style: Chip,Inter Display,62,&H00141414,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,1,0,0,0,100,100,2,0,3,18,0,7,70,70,150,1
Style: Stamp,Inter Display,92,&H002A2AE0,&H00FFFFFF,&H002A2AE0,&H00000000,1,0,0,0,100,100,4,-8,1,6,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    # sous-titres : groupes de 4 mots max, coupés à la ponctuation ; le mot prononcé passe en jaune
    groups, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= 4 or w["word"][-1:] in ".,:…?!" or (w is not words[-1] and words[words.index(w) + 1]["line"] != w["line"]):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    for gi, g in enumerate(groups):
        g_end = groups[gi + 1][0]["start"] - 0.06 if gi + 1 < len(groups) else total
        g_end = min(g_end, g[-1]["end"] + 0.6)
        for k, w in enumerate(g):
            s = w["start"] if k else g[0]["start"] - 0.05
            e = g[k + 1]["start"] if k + 1 < len(g) else g_end
            txt = " ".join(("{\\c&H00D7FF&}" + x["word"] + "{\\c&HFFFFFF&}") if x is w else x["word"] for x in g)
            ev.append(f"Dialogue: 1,{ass_time(s)},{ass_time(e)},Sub,,0,0,0,,{txt}")
    # étiquettes
    for li, text, style in LABELS:
        s = max(0, lines[li]["start"] - 0.05)
        e = next((lines[j]["start"] for j in range(li + 1, len(lines)) if lines[j]["shot"] != lines[li]["shot"]),
                 lines[li]["end"] + 0.4) - 0.1
        if style == "stamp":
            s, e = lines[li]["start"] + 0.05, lines[li]["end"] + 0.35
            ev.append(f"Dialogue: 2,{ass_time(s)},{ass_time(e)},Stamp,,0,0,0,,"
                      f"{{\\pos({W // 2},{int(H * 0.36)})\\fscx160\\fscy160\\t(0,120,\\fscx100\\fscy100)}}{text}")
        else:
            ev.append(f"Dialogue: 2,{ass_time(s)},{ass_time(e)},Chip,,0,0,0,,{{\\fad(80,0)}}{text}")
    p = os.path.join(V, "subs.ass")
    open(p, "w").write(hdr + "\n".join(ev) + "\n")
    return p


def cmd_render():
    lines = json.load(open(os.path.join(A, "lines.json")))
    words = json.load(open(os.path.join(A, "words.json")))
    total = round(dur(os.path.join(A, "voix.wav")), 2)
    segs = [make_segment(s, b - a, i) for i, (s, a, b) in enumerate(shot_times(lines, total))]
    lst = os.path.join(V, "concat.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in segs))
    mix(total)
    ass = make_ass(lines, words, total)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
         "-i", os.path.join(A, "mix.wav"), "-vf", f"ass={ass}:fontsdir=/usr/share/fonts/opentype/inter",
         "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", str(total), OUT])
    print(OUT, round(dur(OUT), 2), "s")
    for s, a, b in shot_times(lines, total):
        print(f"  {s} {a:6.2f} -> {b:6.2f}  ({TAKES[s]})")


if __name__ == "__main__":
    {"music": cmd_music, "render": cmd_render}[sys.argv[1]]()
