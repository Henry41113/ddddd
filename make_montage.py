#!/usr/bin/env python3
"""Montage « skills moto » à partir de captures GTA 6 (1920x1080, 60 i/s).

On ne garde que les passages où ça roule vite et proprement : la chute et l'arrêt derrière les
voitures sont coupés, la longue ligne droite est accélérée, les deux frôlements entre deux voitures
passent au ralenti (images interpolées, fluide), zoom « punch » + flash + whoosh aux vraies coupes.

Rendu vertical TikTok : plan recadré en 3:4 au centre (on voit les voitures frôlées sur les côtés),
fond flou de la même image, étalonnage (contraste, couleurs teal/orange, netteté, vignette),
titre, étiquette « RALENTI », appel au commentaire à la fin.

Sortie 4K (2160x3840) agrandie en lanczos + accentuation, et une copie 1080x1920 pour l'envoi.
Attention : l'agrandissement 4K rend l'image plus nette, il n'invente pas de détails absents de la capture.

    python3 make_montage.py <capture_1.mp4> <capture_2.mp4> [vitesse unique, ex. 1.2]
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "video", "montage")
WHOOSH = os.path.join(ROOT, "audio", "opinion", "sfx_whoosh.wav")
BOOM = os.path.join(ROOT, "audio", "opinion", "sfx_boom.wav")
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-BlackItalic.otf"
FONT_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FPS = "60000/1001"

# (capture, début, fin, vitesse, coupe franche ?)  capture 0 = 30 s en ville, 1 = 15 s sur l'autoroute
SEGMENTS = [
    (0, 12.60, 13.00, 1.0, True),    # accroche : arrivée entre les deux voitures
    (0, 13.00, 13.80, 0.5, False),   # ... passage entre la voiture argentée et la rouge, au ralenti
    (0, 13.80, 14.60, 1.0, False),
    (1, 0.00, 8.00, 1.3, True),      # roue arrière sur l'autoroute (coupé avant la chute à 8,2 s)
    (0, 0.00, 4.60, 1.0, True),      # virage serré et départ en roue arrière
    (0, 4.60, 10.00, 1.8, False),    # longue ligne droite sur le pont : accélérée
    (0, 10.00, 12.60, 1.0, False),
    (0, 14.60, 22.60, 1.15, True),   # slalom dans la circulation
    (0, 22.60, 25.70, 1.0, False),   # le long de la glissière
    (0, 25.70, 26.30, 0.5, False),   # final : entre la voiture blanche et le SUV, au ralenti
    (0, 26.30, 26.60, 1.0, False),   # (coupé avant l'arrêt derrière les voitures)
]


def uniform(speed):
    """Même montage sans ralenti ni accélération locale : toute la vidéo à la même vitesse."""
    return [(0, 12.60, 14.60, speed, True),   # accroche : entre la voiture argentée et la rouge
            (1, 0.00, 8.00, speed, True),     # autoroute, coupé avant la chute
            (0, 0.00, 12.60, speed, True),    # virage, roue arrière, pont
            (0, 14.60, 26.60, speed, True)]   # slalom et final, coupé avant l'arrêt


def build(inputs, segments=SEGMENTS):
    seg_v, seg_a, t, cuts, slows = [], [], 0.0, [], []
    filters = []
    for i, (src, a, b, speed, cut) in enumerate(segments):
        dur = (b - a) / speed
        if cut and i:
            cuts.append(t)
        if speed < 1:
            slows.append((t, t + dur))
        v = (f"[{src}:v]trim=start={a}:end={b},setpts=PTS-STARTPTS,"
             + ("scale=w='2*trunc(iw*(1+0.12*exp(-9*t))/2)':h=-2:eval=frame:flags=bicubic," if cut else "")
             + "crop=810:1080,setsar=1,"
             + f"setpts=PTS/{speed}"
             + (f",minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1" if speed < 1 else "")
             + f",fps={FPS}[v{i}]")
        au = f"[{src}:a]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,atempo={speed}[a{i}]"
        filters += [v, au]
        seg_v.append(f"[v{i}][a{i}]")
        t += dur
    total = t
    filters.append("".join(seg_v) + f"concat=n={len(segments)}:v=1:a=1[cv][ca]")

    # composition verticale + étalonnage + agrandissement 4K
    filters.append("[cv]split=2[fg0][bg0]")
    filters.append("[bg0]scale=-2:1920,crop=1080:1920,boxblur=28:3,eq=brightness=-0.10:saturation=1.25[bg]")
    filters.append("[fg0]scale=1080:1440:flags=lanczos[fg]")
    grade = ("eq=contrast=1.10:saturation=1.28:gamma=0.98,"
             "colorbalance=rs=-0.04:bs=0.06:rh=0.05:bh=-0.05,"
             "vignette=angle=PI/5")
    flashes = ",".join(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.55:t=fill:enable='between(t,{c:.3f},{c + 0.07:.3f})'"
                       for c in cuts)
    slow_lbl = "+".join(f"between(t,{s:.3f},{e:.3f})" for s, e in slows)
    end0 = total - 2.2

    def txt(text, size, y, start=0.0, end=None, font=FONT, color="white", shadow="0xFF2E88"):
        en = f"between(t,{start:.3f},{end:.3f})" if end is not None else f"gte(t,{start:.3f})"
        return (f"drawtext=fontfile={font}:text='{text}':fontsize={size}:fontcolor={color}:x=(w-text_w)/2:y={y}"
                f":borderw={max(4, size // 12)}:bordercolor=black:shadowcolor={shadow}:shadowx={size // 14}"
                f":shadowy={size // 14}:enable='{en}'")
    filters.append(
        "[bg][fg]overlay=0:240," + grade + ","
        "scale=2160:3840:flags=lanczos,unsharp=7:7:0.7:5:5:0.0,"
        + (flashes + "," if flashes else "")
        + txt("SKILLS MOTO • GTA 6", 132, 300) + ","
        + txt("ROUE ARRIÈRE • SLALOM", 80, 500, 0.0, 3.0, FONT_B, "0xFFDE28", "black") + ","
        + (f"drawtext=fontfile={FONT}:text='RALENTI ×0.5':fontsize=96:fontcolor=0x28E1FF:x=(w-text_w)/2:y=2640"
           f":borderw=8:bordercolor=black:enable='{slow_lbl}'," if slows else "")
        + txt("TU FAIS MIEUX ?", 190, 1700, end0) + ","
        + txt("Dis-le en commentaire", 84, 1950, end0 + 0.2, None, FONT_B, "white", "black")
        + "[vout]")

    # son : jeu + whoosh aux coupes + impact au départ
    extra = len(inputs)
    mix, k = ["[ca]"], extra
    for c in cuts:
        ms = int(c * 1000)
        filters.append(f"[{k}:a]volume=-12dB,adelay={ms}|{ms}[w{k}]")
        mix.append(f"[w{k}]")
        k += 1
    filters.append(f"[{k}:a]volume=-8dB[bm]")
    mix.append("[bm]")
    filters.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0,loudnorm=I=-14:TP=-1.5,"
                   f"atrim=0:{total:.3f}[aout]")
    sfx = [WHOOSH] * len(cuts) + [BOOM]
    return filters, sfx, total, cuts, slows


def main():
    inputs = sys.argv[1:3]
    if len(inputs) != 2:
        sys.exit(__doc__)
    speed = float(sys.argv[3]) if len(sys.argv) > 3 else None  # ex. 1.2 : vitesse unique, sans ralenti
    filters, sfx, total, cuts, slows = build(inputs, uniform(speed) if speed else SEGMENTS)
    os.makedirs(OUT_DIR, exist_ok=True)
    tag = f"_x{speed:g}" if speed else ""
    out4k = os.path.join(OUT_DIR, f"moto_skills{tag}_4k.mp4")
    out1080 = os.path.join(OUT_DIR, f"moto_skills{tag}.mp4")
    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error"]
    for f in inputs:
        cmd += ["-i", f]
    for f in sfx:
        cmd += ["-i", f]
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", FPS,
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out4k]
    subprocess.run(cmd, check=True)
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", out4k, "-vf", "scale=1080:1920:flags=lanczos",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "copy", "-movflags", "+faststart", out1080], check=True)
    print(f"OK -> {out4k} et {out1080} ({total:.1f} s, coupes à {[round(c, 2) for c in cuts]}, "
          f"ralentis {[(round(a, 2), round(b, 2)) for a, b in slows]})")


if __name__ == "__main__":
    main()
