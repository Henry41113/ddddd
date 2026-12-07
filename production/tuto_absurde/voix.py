"""Voix off (Piper, voix fr_FR-siwis-medium) puis alignement mot à mot (faster-whisper « small »).

    python3 production/tuto_absurde/voix.py synth
    python3 production/tuto_absurde/voix.py align      # -> words.json + transcription de contrôle
"""
import json, os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, "audio", "tuto_absurde")
SR = 24000

# (texte prononcé, texte affiché, vitesse, silence après en s, plan)
LINES = [
    ("Si ton chien te xabab le grand monarque,", "Si ton chien te xabab le grand monarque,", 1.08, 0.12, "s1"),
    ("tu dois simplement t'allo-doudou le cardigan.", "tu dois simplement t'allo-doudou le cardigan.", 1.08, 0.32, "s2"),
    ("Étape un : tu prends le cardigan par la manche gauche. La gauche du chien.",
     "Étape un : tu prends le cardigan par la manche gauche. La gauche du chien.", 1.12, 0.30, "s3"),
    ("Tu le plisstronnes trois fois, dans le sens du fromage.",
     "Tu le plistronnes trois fois, dans le sens du fromage.", 1.10, 0.25, "s4"),
    ("Jamais le mardi. Le mardi, il glouve.", "Jamais le mardi. Le mardi, il glouve.", 1.0, 0.32, "s4"),
    ("Étape deux : cardigan sur la tête, et tu fixes ton chien droit dans les genoux.",
     "Étape deux : cardigan sur la tête, et tu fixes ton chien droit dans les genoux.", 1.12, 0.30, "s5"),
    ("Il va te dé-xababer tout doucement.", "Il va te dé-xababer tout doucement.", 1.0, 0.25, "s6"),
    ("Et voilà. Grand monarque récupéré.", "Et voilà. Grand monarque récupéré.", 1.0, 0.55, "s7"),
    ("Par contre, si c'est le chat qui te xabab…", "Par contre, si c'est le chat qui te xabab…", 1.0, 0.45, "s8"),
    ("Là, je ne peux plus rien pour toi.", "Là, je ne peux plus rien pour toi.", 0.95, 0.0, "s8"),
]


def synth():
    """Piper, modèle fr_FR-siwis-medium (CC BY 4.0), une phrase à la fois, silences retirés."""
    import soundfile as sf, subprocess, librosa
    model = os.path.join(ROOT, "audio", "opinion", "piper", "fr_FR-siwis-medium.onnx")
    clean = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "highpass=f=90,equalizer=f=3200:t=q:w=1.2:g=3,"
             "acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=2")
    raw, cl = os.path.join(D, "_raw.wav"), os.path.join(D, "_clean.wav")
    out, meta, t = [np.zeros(int(0.10 * SR))], [], 0.10
    for spk, disp, spd, sil, shot in LINES:
        subprocess.run([sys.executable, "-m", "piper", "-m", model, "--length-scale", f"{0.92 / spd:.3f}",
                        "-f", raw, "--", spk], check=True, capture_output=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", clean, "-ar", str(SR), cl],
                       check=True)
        a, _ = librosa.load(cl, sr=SR)
        meta.append(dict(text=disp, spoken=spk, shot=shot, start=round(t, 3), end=round(t + len(a) / SR, 3)))
        out += [a, np.zeros(int(sil * SR))]
        t += len(a) / SR + sil
    for f in (raw, cl):
        os.remove(f)
    a = np.concatenate(out + [np.zeros(int(0.25 * SR))])
    sf.write(os.path.join(D, "voix.wav"), a, SR)
    json.dump(meta, open(os.path.join(D, "lines.json"), "w"), ensure_ascii=False, indent=1)
    print("durée", round(len(a) / SR, 2))
    for m in meta:
        print(m["start"], m["end"], m["text"])


def align():
    import librosa, stable_whisper, warnings
    warnings.filterwarnings("ignore")
    y, _ = librosa.load(os.path.join(D, "voix.wav"), sr=16000)
    lines = json.load(open(os.path.join(D, "lines.json")))
    model = stable_whisper.load_faster_whisper("small", device="cpu", compute_type="int8")
    # 1) contrôle : transcription libre (ce qu'un auditeur entend)
    r = model.transcribe(y.astype(np.float32), language="fr")
    print("ENTENDU :", r.text)
    # 2) alignement forcé sur le texte affiché
    words = []
    for i, c in enumerate(lines):
        a, b = max(0, c["start"] - 0.05), c["end"] + 0.08
        seg = y[int(a * 16000):int(b * 16000)].astype(np.float32)
        r = model.align(seg, c["text"], language="fr")
        for s in r.segments:
            for w in s.words:
                words.append(dict(line=i, word=w.word.strip(), start=round(a + w.start, 3), end=round(a + w.end, 3)))
    json.dump(words, open(os.path.join(D, "words.json"), "w"), ensure_ascii=False, indent=0)
    print(len(words), "mots alignés")


if __name__ == "__main__":
    {"synth": synth, "align": align}[sys.argv[1]]()
