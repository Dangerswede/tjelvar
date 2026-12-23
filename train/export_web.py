"""npz -> en binärfil för webbläsaren: python -m train.export_web modell.npz ut.bin"""
import json, sys, numpy as np
from tjelvar.schema import FIXED, _INTENT_IDS, _CONST_IDS, _NUM_IDS, _SPAN_IDS, _SLOT_IDS
from tjelvar.home import TYPES, DCL
z = np.load(sys.argv[1])
blob, t = bytearray(), {}
def put(a):
    while len(blob) % 4: blob.append(0)
    o = len(blob); blob.extend(a.tobytes()); return o
for k in z.files:
    if k.endswith(":q"):
        t[k[:-2]] = {"s": list(z[k].shape), "o": put(z[k]), "q": put(z[k[:-2] + ":s"].astype("<f4"))}
    elif not k.endswith(":s") and k not in ("cfg", "floret", "floret_step"):
        t[k] = {"s": list(z[k].shape), "o": put(z[k].astype("<f4"))}
fl = z["floret"]
h = {"cfg": json.loads(str(z["cfg"])), "t": t, "floret": {"o": put(fl), "s": list(fl.shape), "step": float(z["floret_step"])},
     "schema": {"fixed": FIXED, "intent": sorted(_INTENT_IDS), "consts": sorted(_CONST_IDS), "num": sorted(_NUM_IDS), "span": sorted(_SPAN_IDS), "slot": list(_SLOT_IDS), "types": TYPES, "dcl": DCL}}
j = json.dumps(h, ensure_ascii=False).encode()
pad = (4 - len(j) % 4) % 4
open(sys.argv[2], "wb").write(len(j).to_bytes(4, "little") + j + b"\0" * pad + bytes(blob))
print(sys.argv[2], round((len(blob) + len(j)) / 1e6, 1), "MB")
