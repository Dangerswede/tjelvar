"""Lär svensk bestämdhetsböjning som suffixregler ur UniMorph (8 378 substantiv). Mäter på undanhållna ord."""
import collections, json, random, sys
P = "../ext/swe/swe"
F = {"N;NOM;SG;INDF": "si", "N;NOM;SG;DEF": "sd", "N;NOM;PL;INDF": "pi", "N;NOM;PL;DEF": "pd"}
forms = collections.defaultdict(dict)
for l in open(P, encoding="utf8"):
    p = l.rstrip("\n").split("\t")
    if len(p) == 3 and p[2] in F and " " not in p[1] and p[0].islower():
        forms[p[0]].setdefault(F[p[2]], p[1].lower())
forms = {k: v for k, v in forms.items() if v.get("si") == k and "sd" in v}
def diff(a, b):
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    return (len(a) - i, b[i:])
def learn(words, key, maxn=9):
    c = collections.defaultdict(collections.Counter)
    for w in words:
        if key not in forms[w]: continue
        d = diff(w, forms[w][key])
        for n in range(0, min(maxn, len(w)) + 1):
            s = ("^" if n == len(w) else "") + w[len(w) - n:]
            c[s][d] += 1
    best = {s: k.most_common(1)[0][0] for s, k in c.items() if k.total() >= (1 if s.startswith("^") else 2) or s == ""}
    def pred(s, table):
        s = s.lstrip("^")
        for n in range(len(s), -1, -1):
            r = table.get(s[len(s) - n:])
            if r: return r
    out = {}
    for s in sorted(best, key=lambda x: len(x.lstrip("^"))):          # behåll bara regler som ändrar något
        if s == "" or pred(s[1:] if not s.startswith("^") else s, out) != best[s]: out[s] = best[s]
    return out
def apply(w, t):
    for n in range(len(w), -1, -1):
        r = t.get(("^" + w) if n == len(w) and "^" + w in t else w[len(w) - n:])
        if r: return w[:len(w) - r[0]] + r[1]
ws = sorted(forms); random.Random(0).shuffle(ws); k = len(ws) // 10
rep = {}
for key in ("sd", "pd", "pi"):
    te = [w for w in ws[:k] if key in forms[w]]
    t = learn(ws[k:], key)
    rep[key] = sum(apply(w, t) == forms[w][key] for w in te) / len(te)
print("träffsäkerhet på undanhållna substantiv:", {a: round(b, 3) for a, b in rep.items()})
rules = {key: {s: list(r) for s, r in learn(ws, key).items()} for key in ("sd", "pd", "pi")}
json.dump(rules, open("tjelvar/morph_rules.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump({w: [forms[w].get(x) for x in ("sd", "pi", "pd")] for w in ws}, open("train/nouns.json", "w"), ensure_ascii=False)
print({k: len(v) for k, v in rules.items()})
