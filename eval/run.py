"""Home Assistants egna svenska testmeningar: python -m eval.run modell.npz|ha a|b [-v]"""
import collections, sys
from eval.common import *
from eval import ha_bench
from eval.ha_map import ha2frame, same_ha


def show(home, fr):
    nm = lambda i: ("@" if home.cands[i].kind != "entity" else "") + " ".join(home.cands[i].words)
    return " ; ".join(" ".join([f.intent, *(f"«{nm(i)}»" for i in f.targets), *(["SAMMA"] if f.same else []), *(["HEMMET"] if f.home else []), *(["UTOM", *map(nm, f.excl)] if f.excl else []), *(f"{k}={v}" for k, v in f.slots.items())]) for f in fr)


def ha(parse, half="a", verbose=True):
    ok = n = 0
    per = collections.defaultdict(lambda: [0, 0])
    for r, d in ha_bench.files(half):
        h = ha_bench.build(d, r.split('/')[0])
        ps = parse(h)
        for t in d["tests"]:
            it = (t.get("intent") or {}).get("name") or r.split("/")[0]
            g = ha2frame(it, t.get("slots"), h)
            for s in t["sentences"]:
                fr, p = ps(s, None)
                try:
                    o = same_ha(h, g, fr)
                except Exception as e:
                    o = False
                    print("FEL", repr(e), s)
                ok += o; n += 1
                per[it][0] += o; per[it][1] += 1
                if verbose and not o:
                    print(f"   ✗ [{r}] {s}   facit {show(h, [g])}   modell {show(h, fr)}")
    print(f"HA-sviten halva {half}: {ok}/{n} = {100 * ok / n:.1f} %   " + "  ".join(f"{k[4:]} {a}/{b}" for k, (a, b) in sorted(per.items()) if a < b))
    return ok, n


def tj(path):
    from tjelvar.runtime import Tjelvar
    m = Tjelvar(path)

    def mk(h):
        m.set_home(h)
        def f(t, here):
            r = m.parse(t, here)
            return r.frames, r.pmin
        return f
    return mk


def base():
    from eval.baseline import HA
    def mk(h):
        x = HA(h)
        return lambda t, here: (x.parse(t, here), 1.0)
    return mk


if __name__ == "__main__":
    a = sys.argv[1:]
    v = "-v" in a
    mk = base() if a[0] == "ha" else tj(a[0])
    for x in a[1:]:
        if x in ("a", "b"):
            ha(mk, x, v)
