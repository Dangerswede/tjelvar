"""Genererar färdigbatchade träningsskärvor. python build.py <ut> <skärvor> <batchar/skärva> <startfrö>"""
import os, pickle, random, sys
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from train.gen import H, P, c, example
from tjelvar.schema import V, EOS
from tjelvar.text import floret_rows, gram_ids, tokenize, word_number

B, N, W, A, G = 4, 64, 8, 2, 56
FL = None


def word_table(words):
    global FL
    if FL is None:
        z = np.load(os.path.join(os.path.dirname(__file__), "floret_q.npz"))
        FL = z["rows"].astype(np.float32) * z["step"]
    g = np.zeros((len(words), G), np.int32)
    f = np.zeros((len(words), FL.shape[1]), np.float32)
    v = np.full(len(words), np.nan, np.float32)
    for i, w in enumerate(words):
        if not w:
            continue
        x = gram_ids(w)[:G]
        g[i, :len(x)] = x
        f[i] = FL[list(floret_rows(w))].mean(0)
        n = word_number(w)
        if n is not None:
            v[i] = n
    return g, f.astype(np.float16), v


def unit(vocab):
    """Ett hem med N yttranden i liknande längd."""
    wid = lambda w: vocab.setdefault(w, len(vocab))
    hm = H()
    cs = hm.enc.cands
    cw = np.zeros((len(cs), W), np.int32)
    ca = np.zeros((len(cs), A), np.int32)
    from tjelvar.text import name_words
    for i, x in enumerate(cs):
        for j, w in enumerate(x.words[:W]):
            cw[i, j] = wid(w)
        if x.area and x.kind == "entity":
            for j, w in enumerate(name_words(x.area)[:A]):
                ca[i, j] = wid(w)
    ct = np.array([x.type_id for x in cs], np.int8)
    cd = np.array([x.dc_id for x in cs], np.int8)
    C = len(cs)
    ex = []
    for _ in range(2 * N):
        here = c(hm.real) if P(.6) else None
        s, ids = example(hm, here)
        t = [wid(k.text) for k in tokenize(s)]
        y = [i if i < V + C else 10000 + i - V - C for i in ids] + [EOS]
        ex.append((t, hm.acand[here] if here else -1, y))
    ex.sort(key=lambda e: 1.2 * len(e[0]) + len(e[2]) + random.random() * 3)
    return [(C, cw, ca, ct, cd, ex[:N]), (C, cw, ca, ct, cd, ex[N:])]


def shard(a):
    path, nb, seed = a
    random.seed(seed)
    vocab = {"": 0}
    us = [u for _ in range(nb * B // 2) for u in unit(vocab)]
    ln = lambda u: max(len(e[0]) for e in u[5])
    us.sort(key=lambda u: (u[0] // 25, ln(u)))
    out = []
    for i in range(0, len(us) - B + 1, B):
        g = us[i:i + B]
        Cm, Um, Tm = max(u[0] for u in g), max(ln(u) for u in g), max(len(e[2]) for u in g for e in u[5])
        b = dict(cw=np.zeros((B, Cm, W), np.int32), ca=np.zeros((B, Cm, A), np.int32), ct=np.zeros((B, Cm), np.int8), cd=np.zeros((B, Cm), np.int8),
                 u=np.zeros((B, N, Um), np.int32), here=np.full((B, N), -1, np.int16), y=np.zeros((B, N, Tm), np.int16))
        for j, (C, cw, ca, ct, cd, ex) in enumerate(g):
            b["cw"][j, :C], b["ca"][j, :C], b["ct"][j, :C], b["cd"][j, :C] = cw, ca, ct, cd
            for k, (t, h, y) in enumerate(ex):
                b["u"][j, k, :len(t)] = t
                b["here"][j, k] = h
                y = np.array(y)
                b["y"][j, k, :len(y)] = np.where(y >= 10000, y - 10000 + V + Cm, y)
        out.append(b)
    random.shuffle(out)
    pickle.dump((word_table(list(vocab)), out), open(path, "wb"), protocol=5)
    return path, len(vocab), len(out)


if __name__ == "__main__":
    out, ns, nb, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    os.makedirs(out, exist_ok=True)
    with Pool(2) as p:
        for r in p.imap(shard, [(f"{out}/{seed + i:05d}.pkl", nb, seed + i) for i in range(ns)]):
            print(*r, flush=True)
