#!/usr/bin/env python3
"""Audio de la vidéo « Opinion impopulaire » : bruitages synthétisés + voix off optionnelle.

Étapes (nom = opinion_goty par défaut, ou opinion_sims) :
  python3 audio_opinion.py piper [nom]      # voix gratuite locale (Piper, voix « siwis ») -> audio/opinion/line_*.mp3
  python3 audio_opinion.py durations [nom] # si audio/opinion/line_0..7.mp3 existent : cale les scènes sur la voix
  python3 make_formats.py <nom>          # rend la vidéo avec ces durées
  python3 audio_opinion.py mix [nom]    # bruitages (+ voix) + couverture -> video/publication/opinion_goty.mp4

Sans fichiers de voix, la vidéo sort avec les seuls bruitages (à compléter par une musique TikTok).
Les bruitages sont générés par ffmpeg (aucun son externe, donc aucun problème de droits).
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
NAME = "opinion_goty"
ADIR = os.path.join(ROOT, "audio", "opinion")
SRC = os.path.join(ROOT, "video", "formats", "opinion_goty.mp4")
OUT = os.path.join(ROOT, "video", "publication", "opinion_goty.mp4")
PAD = 0.35          # respiration après chaque phrase
MIN_SCENE = 1.4     # durée minimale d'une scène (lecture)
HERO_T = 2.3        # image de couverture (accroche entièrement affichée)

# Texte de la voix off : une phrase par scène, tutoiement comme à l'écran, « en ligne » plutôt que « online ».
VOICES = {  # orthographe phonétique pour la synthèse vocale (le texte à l'écran reste normal)
    "opinion_goty": [
        "Opinion impopulaire : Jé Té A six ne mérite pas d'être jeu de l'année.",
        "Je vais te le prouver.",
        "Un : trente images par seconde. Même sur Pé Èsse 5 Pro. En 2026.",
        "Deux : impossible de rejouer une mission. Jé Té A cinq le faisait dès 2013.",
        "Trois. Pas de version PC, pas de mode en ligne.",
        "Et Rockstar l'avoue : pas eu le temps de faire les fléchettes. Après treize années d'attente.",
        "Mon jeu de l'année, c'est Rézidènte Ivil Réquiem.",
        "Prouve-moi que j'ai tort en commentaire.",
    ],
    "opinion_sims": [
        "Jé Té A six, c'est Les Simmse. Et je peux le prouver.",
        "Regarde bien.",
        "Au début du jeu, tu bricoles à la maison.",
        "Tu vas à la salle de sport, pour garder la forme.",
        "Tu médites. Oui. Tu médites.",
        "Tu laisses ton couple seul une journée ? La relation baisse.",
        "Et le soir, tu dois rentrer dormir.",
        "Treize années d'attente, pour jouer aux Simmse, à Miami.",
        "Dis-moi que j'ai tort en commentaire.",
    ],
    "ia_gratuite": [
        "Arrête de payer pour Tchatte Jé Pé Té. Sérieux.",
        "Opeune Aïe l'a reconnu : sur Jé Pé Té six point deux, les abonnés atteignent leurs limites quarante pour cent plus vite.",
        "Un : la version gratuite de Tchatte Jé Pé Té, c'est déjà des messages illimités.",
        "Deux : Jémini gratuit te donne la recherche approfondie, les images, et le mode vocal.",
        "Trois : l'IA chinoise Dîpsîk, c'est cent pour cent gratuit. Mais attention : tes données sont hébergées en Chine.",
        "Quatre : Clôde gratuit, parfait pour écrire. Il se recharge toutes les cinq heures.",
        "Et la meilleure I A ? Les trois premières sont à moins d'un point d'écart.",
        "Et toi, tu es abonné à une I A ? Dis-le en commentaire.",
    ],
    "gta6_pc": [
        "Tu as téléchargé Jé Té A six sur Pé Cé ? Tu t'es fait piéger.",
        "Il n'existe aucune version Pé Cé officielle. Seulement Pé Èsse 5 et Ixbox.",
        "Un : les fausses versions cachent un virus.",
        "Deux : on parle de cent vingt-quatre faux projets. Cinquante-neuf comptes. La même arnaque.",
        "Trois : il neutralise ton antivirus, en douce.",
        "Quatre : il peut donner le contrôle de ton Pé Cé à des pirates.",
        "Mais dans ses propres plaintes, la maison mère de Rockstar parle d'une sortie commerciale à venir. La vraie version Pé Cé, c'est pour plus tard.",
        "Tu l'attends sur Pé Cé, ou t'es déjà sur console ?",
    ],
    "gta6_tue": [
        "Le jeu vidéo est mort. Merci Jé Té A six.",
        "Exagéré ? Sur Plèï Stécheune, les autres jeux ont perdu trente-huit pour cent de joueurs par jour.",
        "Un : Kol of Diouti, moins cinquante-six pour cent.",
        "Deux : Batelfild six, moins cinquante-sept.",
        "Trois : Cyberpunk, moins soixante-trois.",
        "Quatre : Jé Té A six, vingt-sept millions de joueurs par jour. Quatre fois Fortnaïte.",
        "Sauf que samedi soir, Fortnaïte a riposté : record absolu, plus de dix-neuf millions de joueurs en même temps.",
        "Alors, le jeu vidéo est mort ? Team Jé Té A, ou team Fortnaïte ?",
    ],
    "gta6_fini": [
        "Personne n'a terminé Jé Té A six. Même pas toi.",
        "Seulement trois virgule cinq pour cent des joueurs Plèï Stécheune ont vu la fin.",
        "Un : fin novembre, quarante-quatre pour cent n'avaient même pas fini le chapitre un.",
        "Deux : en onze jours, trente-six heures de jeu en moyenne.",
        "Trois : un des patrons de Rockstar a mis quatre-vingts heures, histoire et bonus compris.",
        "Mais Louisse Enrikè, lui, dit l'avoir déjà fini. Entre deux matchs du Pé Èsse Jé.",
        "Et toi, tu en es à quel chapitre ?",
    ],
    "durif": [
        "Il veut interdire le Ouifi. Et il est candidat à la présidentielle.",
        "Son nom : Sylvain Durif. Alias, le Christ cosmique.",
        "Un : remplacer le pétrole par le Vril. Une énergie tirée d'un roman de science-fiction.",
        "Deux : se chauffer, avec ses propres cellules.",
        "Trois : contre les bouchons ? L'ubiquité. Être partout à la fois.",
        "Quatre : la jouvence éternelle. Et la télékinésie.",
        "Aux municipales de 2014, il a obtenu, sept voix. Pas sept pour cent. Sept voix.",
        "Il lui faut cinq cents signatures d'élus avant le douze mars. Tu signerais ?",
    ],
    "ia_cadenas": [  # < 20 s ; la dernière phrase reboucle sur l'accroche
        "Opeune Aïe et Antropique ont trouvé des failles dans une partie du chiffrement d'Internet.",
        "En testant leurs I A inédites.",
        "La Ène Èsse A demande de changer de serrure.",
        "Le quinze mars, Crôme bannira une clé très utilisée.",
        "Pas de menace immédiate. La nouvelle serrure existe déjà.",
        "Ton navigateur l'utilise sûrement. Son nom : Ème Èle Kèm.",
        "Et les failles ? Ils gardent le secret.",
    ],
}
LINES = VOICES[NAME]
TWIST_SFX = {"opinion_goty": "boom", "opinion_sims": "tape", "ia_gratuite": "boom", "gta6_pc": "boom", "gta6_tue": "boom",
             "gta6_fini": "tape", "durif": "tape", "ia_cadenas": "pop"}  # bruitage de la chute
PIPER_MODEL = os.path.join(ROOT, "audio", "opinion", "piper", "fr_FR-siwis-medium.onnx")  # rhasspy/piper-voices (Hugging Face)
PIPER_SPEED = 0.9   # length_scale < 1 = débit plus rapide, plus « TikTok »
# Réglages propres aux formats courts (< 20 s) : débit plus vif, respirations et fin plus courtes
# (la fin courte laisse la vidéo reboucler sur l'accroche).
FAST = {"ia_cadenas": dict(speed=0.82, pad=0.12, tail=0.15)}

SFX = {  # nom -> expression aevalsrc (mono, 44,1 kHz) et durée
    "whoosh": None,  # bruit rose filtré, construit à part
    "boom": ("0.9*sin(2*PI*t*(70-40*t))*exp(-3.5*t)+0.25*sin(2*PI*t*140)*exp(-9*t)", 1.1),
    "hit": ("0.8*sin(2*PI*t*(190-60*t))*exp(-16*t)", 0.35),
    "pop": ("0.6*sin(2*PI*t*880)*exp(-11*t)+0.3*sin(2*PI*t*1320)*exp(-14*t)", 0.4),
    "tape": ("0.7*sin(2*PI*(420*t-260*t*t))*(1-t/0.8)", 0.8),  # disque qui ralentit (« record stop »)
}
GAIN_DB = {"whoosh": -20, "boom": -7, "hit": -11, "pop": -17, "tape": -9}


def select(name):
    """Choisit la vidéo traitée (dossiers, texte de voix)."""
    global NAME, ADIR, SRC, OUT, LINES
    import make_formats
    NAME = name
    ADIR = os.path.join(ROOT, "audio", make_formats.HOT[name]["audio_dir"])
    SRC = os.path.join(ROOT, "video", "formats", f"{name}.mp4")
    OUT = os.path.join(ROOT, "video", "publication", f"{name}.mp4")
    LINES = VOICES[name]


def run(cmd):
    subprocess.run(cmd, check=True)


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def line_path(i):
    return os.path.join(ADIR, f"line_{i}.mp3")


def have_voice():
    return all(os.path.exists(line_path(i)) for i in range(len(LINES)))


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
    import make_formats  # lit audio/<dossier>/durations.json s'il existe
    return make_formats.hot_starts(NAME)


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
    only = {int(k) for k in os.environ.get("ONLY", "").split(",") if k.strip()}
    for i, text in enumerate(LINES):
        if only and i not in only:
            continue
        speed = FAST.get(NAME, {}).get("speed", PIPER_SPEED)
        run([sys.executable, "-m", "piper", "-m", PIPER_MODEL, "--length-scale", str(speed),
             "-f", raw, "--", text])
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", clean, "-ar", "44100",
             "-c:a", "libmp3lame", "-q:a", "2", line_path(i)])
        print(f"phrase {i} : {duration(line_path(i)):.2f} s  {text}")
    if os.path.exists(raw):
        os.remove(raw)


def cmd_durations():
    if not have_voice():
        sys.exit(f"Fichiers de voix manquants dans {ADIR}")
    scenes, lines = [], []
    pad = FAST.get(NAME, {}).get("pad", PAD)
    for i in range(len(LINES)):
        d = duration(line_path(i))
        lines.append(round(d, 3))
        scenes.append(round(max(MIN_SCENE, d + pad), 3))
    scenes[-1] = round(scenes[-1] + FAST.get(NAME, {}).get("tail", 0.6), 3)  # laisser l'appel au débat respirer
    with open(os.path.join(ADIR, "durations.json"), "w") as f:
        json.dump({"scenes": scenes, "lines": lines}, f, indent=1)
    print("Scènes calées sur la voix :", scenes, "total", round(sum(scenes), 2), "s")


def cmd_mix():
    make_sfx()
    starts, total = scene_starts()
    n = len(starts)  # accroche, transition, arguments, chute, appel
    tick = "pop" if NAME == "opinion_sims" else "hit"
    events = [("boom", starts[0]), ("whoosh", starts[1]), ("whoosh", starts[2]), ("boom", starts[2] + 0.1)]
    for i in range(2, n - 2):
        events.append((tick, starts[i] + 0.05))
        if i > 2:
            events.append(("whoosh", starts[i]))
    events += [("whoosh", starts[n - 2]), (TWIST_SFX[NAME], starts[n - 2]), ("whoosh", starts[n - 1]),
               ("pop", starts[n - 1] + 0.3), ("pop", starts[n - 1] + 0.4)]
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
        for i in range(len(LINES)):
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
    select(sys.argv[2] if len(sys.argv) > 2 else "opinion_goty")
    {"piper": cmd_piper, "durations": cmd_durations, "mix": cmd_mix}[sys.argv[1] if len(sys.argv) > 1 else "mix"]()
