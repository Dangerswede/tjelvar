"""python -m eval.more modell.npz oos|syn|lat – falsklarm på riktig svenska, nya slumphem, svarstid."""
import glob, random, sys, time
import numpy as np
from eval.common import *
from eval.andra_hem import LANDET, LANDET_T
from tjelvar.runtime import Tjelvar

ACT = lambda f: f.intent not in ("unknown", "greet", "thanks", "who", "help", "how", "joke", "night", "morning", "nevermind", "yes", "no")


def oos(m, split="test"):
    """Meningar ur LinES och PUD (romaner, nyheter, Wikipedia). Ingen av korpusarna används i träningen (den använder Talbanken och Europarl)."""
    S = []
    for f in glob.glob(f"{HERE}/../../ext/UD_Swedish-PUD/*.conllu") + glob.glob(f"{HERE}/../../ext/UD_Swedish-LinES/*.conllu"):
        S += [l[9:].strip().rstrip(".!?") for l in open(f, encoding="utf8") if l.startswith("# text = ")]
    S = [s for s in S if 2 <= len(s.split()) <= 14]
    random.Random(0).shuffle(S)
    S = S[:1500]
    m.set_home(LANDET)
    wrong = []
    for s in S:
        r = m.parse(s, "Kök")
        if any(map(ACT, r.frames)):
            wrong.append((round(r.pmin, 2), s, [f.intent for f in r.frames]))
    q = {"q", "which", "all", "count", "measure", "time", "date", "weather", "timer_status", "list_show"}
    sure = [w for w in wrong if w[0] >= .55]
    act = [w for w in sure if not set(w[2]) <= q]
    print(f"FALSKLARM på {len(S)} vanliga svenska meningar: tolkas som kommando {len(wrong)} ({100 * len(wrong) / len(S):.1f} %), över osäkerhetsgränsen {len(sure)} ({100 * len(sure) / len(S):.1f} %), varav skulle ha ändrat något {len(act)} ({100 * len(act) / len(S):.1f} %)")
    for w in sorted(act, reverse=True)[:12]:
        print("  ", *w)
    return len(S), len(wrong), len(sure), len(act)


def syn(m, n=1500, seed=777001):
    """Helt nya slumphem med påhittade rum och prylar, samma brus som i träningen."""
    from train.gen import H, P, c, example
    from tjelvar.schema import decode
    random.seed(seed)
    ok = k = 0
    while k < n:
        hm = H()
        m.set_home(hm.enc)
        for _ in range(25):
            here = c(hm.real) if P(.6) else None
            t, ids = example(hm, here)
            g = decode(ids, len(hm.enc.cands), tokenize(t), t)
            r = m.parse(t, here)
            try:
                ok += ops_key(hm.enc, r.frames, here) == ops_key(hm.enc, g, here)
            except Exception:
                pass
            k += 1
    print(f"NYA SLUMPHEM: {ok}/{k} = {100 * ok / k:.1f} % rätt utfall")
    return ok, k


def lat(m):
    h = LANDET
    t = time.perf_counter(); m.set_home(h); t1 = time.perf_counter() - t
    m._wc.clear(); m.set_home(h)
    t = time.perf_counter(); m.set_home(h); t2 = time.perf_counter() - t
    T = [(l.split(" => ")[0], "Kök") for l in LANDET_T.strip().splitlines()]
    d = []
    for x, a in T * 2:
        s = time.perf_counter(); m.parse(x, a); d.append((time.perf_counter() - s) * 1000)
    d = np.array(d[len(T):])
    print(f"SVARSTID NumPy: median {np.median(d):.0f} ms, 95 % {np.percentile(d, 95):.0f} ms; koda hemmet {t1 * 1000:.0f} ms ({len(h.cands)} saker)")
    return float(np.median(d)), float(np.percentile(d, 95)), t1 * 1000


if __name__ == "__main__":
    m = Tjelvar(sys.argv[1])
    for a in sys.argv[2:]:
        dict(oos=oos, syn=syn, lat=lat)[a](m)
