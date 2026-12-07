import numpy as np, soundfile as sf, json, sys
from kokoro import KPipeline
p = KPipeline(lang_code='f', repo_id='hexgrad/Kokoro-82M')
SR=24000
# (spoken text, display text, speed, silence after in s)
CLAUSES = [
 ("Ce petit cadenas protège tes mots de passe.", "Ce petit cadenas protège tes mots de passe.", 1.1, 0.30),
 ("Opène Èï Aïe et Antropik ont trouvé des failles dans une partie de la cryptographie d'Internet.", "OpenAI et Anthropic ont trouvé des failles dans une partie de la cryptographie d'Internet.", 1.22, 0.30),
 ("Lesquelles ?", "Lesquelles ?", 1.0, 0.40),
 ("Ils ne le disent pas.", "Ils ne le disent pas.", 1.05, 0.35),
 ("Chrome, lui, accélère.", "Chrome, lui, accélère.", 1.05, 0.50),
 ("Et toi ?", "Et toi ?", 1.0, 0.25),
 ("Navigateur à jour : ta connexion est souvent déjà chiffrée en post-quantique.", "Navigateur à jour : ta connexion est souvent déjà chiffrée en post-quantique.", 1.18, 0.25),
 ("Un chiffrement fondé sur d'autres mathématiques, que ces failles ne touchent pas.", "Un chiffrement fondé sur d'autres mathématiques, que ces failles ne touchent pas.", 1.12, 0.0),
]
def trim(a, thr=0.01):
    idx=np.where(np.abs(a)>thr)[0]
    return a[max(0,idx[0]-int(0.02*SR)): idx[-1]+int(0.06*SR)]
out=[]; meta=[]; t=0.06
out.append(np.zeros(int(0.06*SR)))
for spk, disp, spd, sil in CLAUSES:
    a=trim(np.concatenate([x.numpy() if hasattr(x,'numpy') else x for _,_,x in p(spk, voice='ff_siwis', speed=spd)]))
    meta.append(dict(text=disp, spoken=spk, start=round(t,3), end=round(t+len(a)/SR,3)))
    out.append(a); t+=len(a)/SR
    out.append(np.zeros(int(sil*SR))); t+=sil
a=np.concatenate(out+[np.zeros(int(0.08*SR))])
sf.write(sys.argv[1]+"/voice_v3.wav", a, SR)
json.dump(meta, open(sys.argv[1]+"/clauses.json","w"), ensure_ascii=False, indent=1)
print("total", round(len(a)/SR,2))
for m in meta: print(m["start"], m["end"], m["text"])
