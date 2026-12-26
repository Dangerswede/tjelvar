"""python export.py runs/namn/last.pt ut.npz [int8|f32]"""
import json, sys, numpy as np, torch
src, dst, mode = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "int8"
s = torch.load(src, weights_only=True)
z = np.load("train/floret_q.npz")
out = {"cfg": np.array(json.dumps(s["cfg"])), "floret": z["rows"], "floret_step": z["step"]}
for k, v in s["ema"].items():
    v = v.float().numpy()
    if mode == "int8" and v.ndim == 2 and v.size > 5000 and not k.endswith(".rb"):
        sc = np.maximum(np.abs(v).max(1), 1e-8) / 127
        out[k + ":q"], out[k + ":s"] = np.round(v / sc[:, None]).astype(np.int8), sc.astype(np.float32)
    else:
        out[k] = v.astype(np.float32 if mode == "f32" or v.size < 5000 else np.float16)
np.savez_compressed(dst, **out)
import os
print(dst, round(os.path.getsize(dst) / 1e6, 1), "MB, steg", s.get("st", "-"))
