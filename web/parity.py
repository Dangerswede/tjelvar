"""Jämför JavaScript mot NumPy på ett testhem: python web/parity.py modell.npz modell.bin"""
import json, subprocess, sys
sys.path.insert(0, ".")
from eval.common import *
from tjelvar.runtime import Tjelvar
from eval.andra_hem import LANDET, LANDET_T
h = LANDET; m = Tjelvar(sys.argv[1]); m.set_home(h)
T = [(l.split(" => ")[0], "Kök") for l in LANDET_T.strip().splitlines()]
cs = [dict(kind=c.kind, words=c.words, type=c.type_id, dc=c.dc_id, area=c.area, refs=c.refs, label=" ".join(c.words)) for c in h.cands]
json.dump({"cands": cs, "T": T}, open("/tmp/par.json", "w"))
js = '''const T=require("./web/tjelvar.js"),fs=require("fs");const b=fs.readFileSync(process.argv[1]);const m=new T.Model(b.buffer.slice(b.byteOffset,b.byteOffset+b.length));
const d=JSON.parse(fs.readFileSync("/tmp/par.json"));let t=performance.now();m.setHome({cands:d.cands});const h=performance.now()-t;t=performance.now();
const r=d.T.map(([x,a])=>{const q=m.parse(x,a);return [q.trace.map(y=>y.id),q.pmin]});console.log(JSON.stringify({r,h,p:(performance.now()-t)/d.T.length}))'''
o = json.loads(subprocess.run(["node", "-e", js, sys.argv[2]], capture_output=True, text=True, check=True).stdout)
same, dmax = 0, 0
for (t, a), (ids, p) in zip(T, o["r"]):
    r = m.parse(t, a); same += ids == r.ids; dmax = max(dmax, abs(p - r.pmin))
print(f"identiska symbolföljder JS/NumPy: {same}/{len(T)}, största skillnad i sannolikhet {dmax:.5f}, hemkodning {o['h']:.0f} ms, tolkning {o['p']:.0f} ms (node)")
for (t, a), (ids, p) in zip(T, o["r"]):
    r = m.parse(t, a)
    if abs(p - r.pmin) > .002: print(repr(t), a, round(p, 4), round(r.pmin, 4), ids == r.ids)
from tjelvar.text import *
ws = sorted({w for c in h.cands for w in c.words} | {k.text for t, _ in T for k in tokenize(t)})
js = '''const T=require("./web/tjelvar.js");const w=JSON.parse(process.argv[1]);console.log(JSON.stringify(w.map(x=>[T.gramIds(x,16384),T.floretRows(x),T.wordNumber(x),T.phonetic(x)])))'''
o2 = json.loads(subprocess.run(["node", "-e", js, json.dumps(ws)], capture_output=True, text=True, check=True).stdout)
for w, (g, f, n, ph) in zip(ws, o2):
    if tuple(g) != gram_ids(w)[:56] or tuple(f) != floret_rows(w) or n != word_number(w): print("ORD", w, ph, phonetic(w), tuple(g) == gram_ids(w)[:56], tuple(f) == floret_rows(w), n, word_number(w))
