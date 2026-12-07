import json, sys, numpy as np, librosa, stable_whisper, warnings
warnings.filterwarnings("ignore")
d=sys.argv[1]
y,_=librosa.load(f"{d}/voice_v3.wav", sr=16000)
cl=json.load(open(f"{d}/clauses.json"))
model=stable_whisper.load_faster_whisper("small", device="cpu", compute_type="int8")
words=[]
for i,c in enumerate(cl):
    a=max(0,c["start"]-0.05); b=c["end"]+0.08
    seg=y[int(a*16000):int(b*16000)].astype(np.float32)
    r=model.align(seg, c["text"], language="fr")
    ws=[w for s in r.segments for w in s.words]
    for w in ws:
        words.append(dict(line=i, word=w.word.strip(), start=round(a+w.start,3), end=round(a+w.end,3)))
json.dump(words, open(f"{d}/words.json","w"), ensure_ascii=False, indent=0)
for w in words: print(w["line"], f'{w["start"]:6.2f}-{w["end"]:6.2f}', w["word"])
