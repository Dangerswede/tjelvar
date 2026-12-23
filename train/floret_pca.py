"""Komprimerar svenska floret-vektorer (CC0, Explosion/OSCAR) 300 -> 128 dim med PCA viktad på verkligt ordbruk."""
import glob, os, sys, numpy as np, spacy
sys.path.insert(0, ".")
from tjelvar.text import floret_rows
T = spacy.load(glob.glob("../ext/sv_vec/*/sv_core_news_md-3.8.0")[0], exclude=["parser", "ner", "tagger"]).vocab.vectors.data
ws = [l.split()[0] for l in open("../ext/FrequencyWords/content/2018/sv/sv_50k.txt", encoding="utf8")][:40000]
X = np.stack([T[list(floret_rows(w))].mean(0) for w in ws])
mu = X.mean(0)
_, S, Vt = np.linalg.svd(X - mu, full_matrices=False)
print("förklarad varians 128 dim:", (S[:128] ** 2).sum() / (S ** 2).sum())
R = (T - mu) @ Vt[:128].T
s = (X - mu) @ Vt[:128].T
R /= s.std(0).mean() * 3
q = np.abs(R).max() / 127
print("int8-steg", q, "typisk storlek", np.abs(R).mean())
Rq = np.clip(np.round(R / q), -127, 127).astype(np.int8)
np.savez("train/floret_q.npz", rows=Rq, step=np.float32(q))
f = lambda w: (Rq[list(floret_rows(w))].astype(float) * q).mean(0)
cs = lambda a, b: f(a) @ f(b) / np.linalg.norm(f(a)) / np.linalg.norm(f(b))
for a, b in [("lampan", "armaturen"), ("lampan", "mjölken"), ("soffa", "fåtölj"), ("kylan", "värmen"), ("vardagsrummet", "sovrummet"), ("vardagsrummet", "bilen")]: print(a, b, round(cs(a, b), 2))
