"""Kör Tjelvar i ren NumPy. Ingen GPU, inget PyTorch, inget Ollama: bara den här filen och en viktfil."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .home import TID, Home
from .schema import BOS, EOS, FID, FIXED, Frame, Grammar, V, decode
from .text import floret_rows, gram_ids, name_words, phonetic, tokenize, word_number


_SENSORS = {TID["sensor"], TID["binary_sensor"]}


def _soft(x):
    x = x - x.max(-1, keepdims=True)
    np.exp(x, out=x)
    x /= x.sum(-1, keepdims=True)
    return x


def _num_feats(v):
    f = np.zeros(21, np.float32)
    if v is None:
        return f
    f[:4] = 1, math.log1p(v) / 8, min(v / 100, 1), v % 1 > 0
    if v == int(v) and v <= 10:
        f[4 + int(v)] = 1
    for i, (a, b) in enumerate(((10, 17), (17, 26), (26, 60), (60, 100), (100, 1000), (1000, 1e9))):
        f[15 + i] = a < v <= b
    return f


@dataclass
class Result:
    text: str
    frames: list[Frame]
    p: float                        # sannolikhet för hela tolkningen
    pmin: float                     # osäkraste enskilda valet
    ids: list[int] = field(default_factory=list)
    next_best: tuple[list[int], float] | None = None        # början av den näst troligaste tolkningen, och hur trolig den är


class Tjelvar:
    def __init__(self, path: str | Path):
        z = np.load(path, allow_pickle=False)
        self.cfg = json.loads(str(z["cfg"]))
        self.w = {}
        for k in z.files:
            if k.endswith(":q"):                              # int8 med en skala per rad
                self.w[k[:-2]] = z[k].astype(np.float32) * z[k[:-2] + ":s"].astype(np.float32)[:, None]
            elif not k.endswith(":s") and k not in ("cfg", "floret", "floret_step"):
                self.w[k] = z[k].astype(np.float32)
        self.floret, self.fstep = z["floret"], float(z["floret_step"])
        self.h, self.rel = self.cfg["heads"], self.cfg["rel"]
        self._wc: dict[str, np.ndarray] = {}
        self.home: Home | None = None

    # -- byggstenar
    def _lin(self, n, x):
        return x @ self.w[n + ".weight"].T

    def _rms(self, n, x):
        return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-6) * self.w[n + ".g"]

    def _kv(self, n, m):
        K, D = m.shape
        x = self._lin(n + ".kv", m).reshape(K, 2, self.h, D // self.h).transpose(1, 2, 0, 3)
        return x[0], x[1]                                     # [H,K,d]

    def _attn(self, n, x, kv, bias=None):
        Q, D = x.shape
        q = self._lin(n + ".q", x).reshape(Q, self.h, -1).transpose(1, 0, 2)
        a = q @ kv[0].transpose(0, 2, 1) * (D // self.h) ** -0.5
        if bias is not None:
            a += bias
        return self._lin(n + ".o", (_soft(a) @ kv[1]).transpose(1, 0, 2).reshape(Q, D))

    def _bias(self, n, Q, K, off=0):
        i = np.clip(np.arange(K)[None] - (np.arange(Q)[:, None] + off), -self.rel, self.rel) + self.rel
        return self.w[n + ".rb"][:, i]

    def _ff(self, n, x):
        g, h = np.split(self._lin(n + ".ff.a", self._rms(n + ".n2", x)), 2, -1)
        return self._lin(n + ".ff.b", g / (1 + np.exp(-np.clip(g, -60, 60))) * h)

    # -- ord och hem
    def word(self, w: str) -> np.ndarray:
        v = self._wc.get(w)
        if v is None:
            if len(self._wc) > 20000:
                self._wc.clear()
            x = self.w["wn.weight"] @ _num_feats(word_number(w))
            if self.cfg["use_grams"]:
                g = gram_ids(w, self.cfg["buckets"])[:56]
                x = x + self.w["wg.weight"] @ (self.w["grams"][list(g)].sum(0) / math.sqrt(len(g)))
            if self.cfg["use_floret"]:
                x = x + self.w["wf.weight"] @ (self.floret[list(floret_rows(w))].mean(0, dtype=np.float32) * self.fstep)
            v = self._wc[w] = self._rms("wnorm", x)
        return v

    def set_home(self, home: Home) -> None:
        """Kodar hemmet en gång. Görs om först när enheter ändras."""
        W, seg, cv, keys, own = self.w, self.w["seg.weight"], [], [], []
        for ci, c in enumerate(home.cands):
            t = W["ty.weight"][c.type_id] + W["dc.weight"][c.dc_id]
            nm = c.words[:8]
            ar = name_words(c.area)[:2] if c.area and c.kind == "entity" else []
            x = np.stack([t + seg[0], *(self.word(w) + seg[1] for w in nm), *(self.word(w) + seg[2] for w in ar)])
            for i in range(self.cfg["ent_layers"]):
                n = f"ent.{i}"
                h = self._rms(n + ".n1", x)
                x = x + self._attn(n + ".sa", h, self._kv(n + ".sa", h), self._bias(n + ".sa", len(x), len(x)))
                x = x + self._ff(n, x)
            cv.append(x[0])
            keys.append(x[1:1 + len(nm)] + x[0])
        self.home = home
        self.cv = self._rms("cn", np.stack(cv))
        mem = self._rms("kn", np.concatenate(keys))
        self.mem_kv = [self._kv(f"enc.{i}.xa.0", mem) for i in range(self.cfg["enc_layers"])]
        self.cv_kv = [self._kv(f"dec.{i}.xa.1", self.cv) for i in range(self.cfg["dec_layers"])]
        self.ck, self.cin = self._lin("kc", self.cv), self._lin("pc", self.cv)
        # apparater = första namnordet hos minst tre enheter varav minst två givare: "Volvo …", "Diskmaskin …"
        grp: dict[str, list[int]] = {}
        for c in home.cands:
            if c.kind == "entity" and len(c.words) > 1 and len(c.words[0]) > 2 and c.words[0].isalpha():
                grp.setdefault(c.words[0], []).append(c.type_id in _SENSORS)
        rooms = {phonetic(w) for c in home.cands if c.kind != "entity" for w in c.words}
        self.devices = {w for w, v in grp.items() if len(v) >= 3 and sum(v) >= 2 and phonetic(w) not in rooms}

    # -- tolkning
    def parse(self, text: str, here: str | None = None, start: list[int] | None = None) -> Result:
        """start = symboler som redan är bestämda, för att följa en annan tolkning än den troligaste."""
        toks = tokenize(text)[:39]
        if not toks:
            return Result(text, [Frame("unknown")], 1.0, 1.0)
        a = self.home.area_cand(here) if here else None
        ctx = self.w["nohere"] if a is None else self._lin("here", self.cv[a])
        x = np.stack([ctx + self.w["seg.weight"][3], *(self.word(t.text) for t in toks)])
        n = len(x)
        for i in range(self.cfg["enc_layers"]):
            p = f"enc.{i}"
            h = self._rms(p + ".n1", x)
            x = x + self._attn(p + ".sa", h, self._kv(p + ".sa", h), self._bias(p + ".sa", n, n))
            x = x + self._attn(p + ".xa.0", self._rms(p + ".nx.0", x), self.mem_kv[i])
            x = x + self._ff(p, x)
        enc = self._rms("en", x)
        C, L = len(self.cv), self.cfg["dec_layers"]
        ekv = [self._kv(f"dec.{i}.xa.0", enc) for i in range(L)]
        wk, win = self._lin("kw", enc[1:]), self._lin("pw", enc[1:])
        gr = Grammar(C, len(toks), [i for i, t in enumerate(toks) if t.num is not None])
        cache = [None] * L
        k = np.exp(self.w["tau"]) / math.sqrt(self.cfg["d"])
        ids, lp, pmin, t, alt = [], 0.0, 1.0, BOS, None
        for step in range(48):
            y = self.w["fix"][t] if t < V else self.cin[t - V] if t < V + C else win[t - V - C]
            y = y[None]
            for i in range(L):
                p = f"dec.{i}"
                h = self._rms(p + ".n1", y)
                kk, vv = self._kv(p + ".sa", h)
                cache[i] = (kk, vv) if cache[i] is None else (np.concatenate([cache[i][0], kk], 1), np.concatenate([cache[i][1], vv], 1))
                y = y + self._attn(p + ".sa", h, cache[i], self._bias(p + ".sa", 1, step + 1, step))
                y = y + self._attn(p + ".xa.0", self._rms(p + ".nx.0", y), ekv[i])
                y = y + self._attn(p + ".xa.1", self._rms(p + ".nx.1", y), self.cv_kv[i])
                y = y + self._ff(p, y)
            y = self._rms("dn", y)[0]
            lg = np.concatenate([self.w["fix"] @ (self.w["qf.weight"] @ y) * k[0] * 4, self.ck @ (self.w["qc.weight"] @ y) * k[1],
                                 wk @ (self.w["qw.weight"] @ y) * k[2]])
            pr = _soft(lg)
            ok = np.array(gr.allowed())
            t = int(ok[np.argmax(lg[ok])])
            q = float(pr[t])
            if start and step < len(start):
                t, q = start[step], 1.0
            elif ids == [FID["q"]] and (t == EOS or V <= t < V + C):          # finns uppgiften? räkna ihop allt som kan vara den (två givare för samma batteri), inte var för sig
                m = float(pr[V:V + C].sum())
                if m > pr[EOS]:
                    t, q = V + int(np.argmax(lg[V:V + C])), max(m, q)
            if q < pmin:
                j = int(ok[np.argmax(np.where(ok == t, -np.inf, lg[ok]))])
                alt = ([*ids, j], float(pr[j]))
            lp += math.log(max(q, 1e-9))
            pmin = min(pmin, q)
            ids.append(t)
            if t == EOS:
                break
            gr.push(t)
        fr = decode(ids, C, toks, text)
        if self._wrong_device(fr, toks):
            if fr[0].intent == "q":
                fr[0].targets = []                            # uppgiften finns inte: säg det
            else:
                pmin = min(pmin, 0.3)                         # fråga innan något händer
        return Result(text, fr, math.exp(lp), pmin, ids, alt)

    def _wrong_device(self, fr, toks) -> bool:
        """Sanningskontroll: nämns en apparat ("volvon") men pekaren hamnade på en annan ("Kia Lås")?"""
        if len(fr) != 1 or len(fr[0].targets) != 1 or self.home.cands[fr[0].targets[0]].kind != "entity":
            return False
        said = {d for t in toks for d in self.devices if t.text.startswith(d) and len(t.text) - len(d) <= 3 or phonetic(t.text) == phonetic(d)}
        return bool(said) and not {phonetic(d) for d in said} & {phonetic(w) for w in self.home.cands[fr[0].targets[0]].words}
