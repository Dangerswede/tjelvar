"""Kontrollerar att NumPy-körningen ger samma siffror som PyTorch: python -m train.parity ck.pt modell.npz"""
import sys, random, numpy as np, torch
from tjelvar.runtime import Tjelvar as NP
from tjelvar.schema import V, EOS
from tjelvar.text import tokenize
from train.model import Cfg, Tjelvar
from train.build import word_table, W, A
from train.gen import H, example, c, name_words
s = torch.load(sys.argv[1], weights_only=True)
m = Tjelvar(Cfg(**s["cfg"])); m.load_state_dict(s["ema"]); m.eval()
r = NP(sys.argv[2])
random.seed(9)
mx, same, n = 0, 0, 0
for _ in range(6):
    hm = H()
    r.set_home(hm.enc)
    for _ in range(8):
        here = c(hm.real)
        t, _ids = example(hm, here)
        res = r.parse(t, here)
        vocab = {"": 0}
        wid = lambda w: vocab.setdefault(w, len(vocab))
        cs = hm.enc.cands
        cw, ca = np.zeros((1, len(cs), W), int), np.zeros((1, len(cs), A), int)
        for i, x in enumerate(cs):
            for j, w in enumerate(x.words[:W]): cw[0, i, j] = wid(w)
            if x.area and x.kind == "entity":
                for j, w in enumerate(name_words(x.area)[:A]): ca[0, i, j] = wid(w)
        u = np.array([[[wid(k.text) for k in tokenize(t)]]])
        g, f, v = word_table(list(vocab))
        T = lambda a: torch.from_numpy(np.asarray(a))
        b = dict(cw=T(cw), ca=T(ca), ct=T([[x.type_id for x in cs]]), cd=T([[x.dc_id for x in cs]]), u=T(u), here=T([[hm.acand[here]]]), y=T([[res.ids]]))
        with torch.no_grad():
            lg, y = m((T(g).long(), T(f.astype(np.float32)), T(v)), b)
        p = torch.softmax(lg[0], -1).gather(1, y[0][:, None])[:, 0]
        mx = max(mx, abs(float(p.log().sum()) - np.log(res.p)))
        same += bool((lg[0].argmax(-1) == y[0]).all()); n += 1
print("största avvikelse i log-sannolikhet:", round(mx, 4), "| samma val som torch:", same, "/", n)
