"""python fit.py <namn> <timmar-eller-steg> [nyckel=värde ...]. Återupptar från senaste checkpoint."""
import glob, json, math, os, pickle, random, sys, time
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tjelvar.home import TID
from tjelvar.schema import FID
from train.model import Cfg, Tjelvar, asdict, loss_fn

torch.set_num_threads(2)


def load(path):
    (g, f, v), bs = pickle.load(open(path, "rb"))
    return g, f, v, bs


def prep(g, f, v, b):
    """Bara batchens unika ord bäddas in."""
    ix = [b["cw"], b["ca"], b["u"]]
    uq, inv = np.unique(np.concatenate([x.ravel() for x in ix]), return_inverse=True)
    if uq[0] != 0:
        uq, inv = np.concatenate([[0], uq]), inv + 1
    o, r = 0, []
    for x in ix:
        r.append(torch.from_numpy(inv[o:o + x.size].reshape(x.shape)).long())
        o += x.size
    T = (torch.from_numpy(g[uq]).long(), torch.from_numpy(f[uq].astype(np.float32)), torch.from_numpy(v[uq]))
    return T, dict(cw=r[0], ca=r[1], u=r[2], ct=torch.from_numpy(b["ct"]).long(), cd=torch.from_numpy(b["cd"]).long(), here=torch.from_numpy(b["here"]).long(), y=torch.from_numpy(b["y"]).long())


def grow(old, new):
    """Vikter från en äldre version: symboler och enhetstyper som tillkommit sist får börja som sin närmaste släkting."""
    kin = {"fix": FID["d:cover"], "ty.weight": TID["cover"]}
    out = {}
    for k, v in new.items():
        o = old[k].float()
        if o.shape != v.shape:
            assert k in kin and o.shape[1:] == v.shape[1:] and len(o) < len(v), k
            print("växer", k, tuple(o.shape), "->", tuple(v.shape), flush=True)
            o = torch.cat([o, o[kin[k]][None].repeat(len(v) - len(o), 1)])
        out[k] = o
    return out


def main():
    name, steps = sys.argv[1], int(sys.argv[2])
    kv = dict(x.split("=") for x in sys.argv[3:])
    data = kv.pop("data", "/tmp/d0")
    lr, stop = float(kv.pop("lr", 1.2e-3)), int(kv.pop("stop", 10 ** 9))
    init = kv.pop("init", "")
    cfg = Cfg(**{k: type(getattr(Cfg, k))(eval(v)) for k, v in kv.items()})
    out = f"runs/{name}"
    os.makedirs(out, exist_ok=True)
    torch.manual_seed(0)
    m = Tjelvar(cfg)
    print("parametrar", sum(p.numel() for p in m.parameters()) / 1e6, "M", flush=True)
    dec = [p for n, p in m.named_parameters() if p.dim() == 2 and "grams" not in n]
    oth = [p for n, p in m.named_parameters() if not (p.dim() == 2 and "grams" not in n)]
    opt = torch.optim.AdamW([{"params": dec, "weight_decay": .02}, {"params": oth, "weight_decay": 0}], lr=lr, betas=(.9, .98), fused=True)
    ema = {k: v.clone() for k, v in m.state_dict().items()}
    st = 0
    ck = f"{out}/last.pt"
    if os.path.exists(ck):
        s = torch.load(ck, weights_only=True)
        m.load_state_dict(s["m"]); opt.load_state_dict(s["o"]); ema = s["ema"]; st = s["st"]
        print("återupptar från steg", st, flush=True)
    elif init:
        ema = grow(torch.load(init, weights_only=True)["ema"], m.state_dict())
        m.load_state_dict(ema); ema = {k: v.clone() for k, v in ema.items()}
    files = sorted(glob.glob(f"{data}/*.pkl"))
    per = len(load(files[0])[3])
    t0, acc, ls, n = time.time(), 0, 0, 0
    m.train()
    while st < min(steps, stop):
        fi = (st // per) % len(files)
        g, f, v, bs = load(files[fi])
        for b in bs[st % per:]:
            T, x = prep(g, f, v, b)
            w = min(1, (st + 1) / 300)
            a = lr * w * (.02 + .98 * .5 * (1 + math.cos(math.pi * st / steps)))
            for q in opt.param_groups:
                q["lr"] = a
            with torch.autocast("cpu", torch.bfloat16):
                lg, y = m(T, x)
            l, ok = loss_fn(lg, y)
            l.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
            opt.step(); opt.zero_grad(set_to_none=True)
            st += 1
            d = min(.999, (st + 1) / (st + 10))
            with torch.no_grad():
                for k, p in m.state_dict().items():
                    ema[k].lerp_(p, 1 - d)
            ls += l.item(); acc += ok.item(); n += 1
            if st % 100 == 0:
                print(f"steg {st} förlust {ls / n:.4f} exakt {acc / n:.3f} lr {a:.2e} {(time.time() - t0) / n * 1000:.0f} ms/steg", flush=True)
                t0, acc, ls, n = time.time(), 0, 0, 0
            if st % 500 == 0 or st >= min(steps, stop):
                torch.save({"m": m.state_dict(), "o": opt.state_dict(), "ema": ema, "st": st, "cfg": asdict(cfg)}, ck + ".tmp")
                os.replace(ck + ".tmp", ck)
            if st >= min(steps, stop):
                break


if __name__ == "__main__":
    main()
