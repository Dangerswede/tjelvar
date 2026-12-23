"""Tjelvar: en liten pekar-transformer från grunden.

  ord  = projicerad floret (fryst, förtränad) + egna n-gram (stavning + ljud) + talegenskaper
  hem  = varje enhet/rum kodas var för sig (cachebart, ordningsoberoende)
  text = självuppmärksamhet + korsuppmärksamhet mot alla ord i hemmet
  svar = autoregressiv avkodare vars utrymme är [fasta symboler | saker i hemmet | ord i yttrandet]
"""
import math, os, sys
from dataclasses import dataclass, asdict
import torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tjelvar.home import DCL, TYPES
from tjelvar.schema import V


@dataclass
class Cfg:
    d: int = 256
    heads: int = 8
    ff: int = 512
    ent_layers: int = 1
    enc_layers: int = 4
    dec_layers: int = 3
    buckets: int = 16384
    gram_dim: int = 96
    floret_dim: int = 128
    rel: int = 16
    drop: float = 0.0
    use_floret: bool = True
    use_grams: bool = True


def num_feats(v):
    """Talegenskaper: är tal, exakt 0-10, storleksordning, bråkdel."""
    ok = ~torch.isnan(v)
    x = torch.nan_to_num(v)
    f = [ok.float(), torch.log1p(x) / 8, (x / 100).clamp(max=1), ((x % 1) > 0).float()]
    f += [((x == i) & ok).float() for i in range(11)]
    f += [((x > a) & (x <= b) & ok).float() for a, b in ((10, 17), (17, 26), (26, 60), (60, 100), (100, 1000), (1000, 1e9))]
    return torch.stack(f, -1)


class RMS(nn.Module):
    def __init__(s, d):
        super().__init__()
        s.g = nn.Parameter(torch.ones(d))

    def forward(s, x):
        return x * (x.float().pow(2).mean(-1, keepdim=True) + 1e-6).rsqrt().to(x.dtype) * s.g


class Attn(nn.Module):
    def __init__(s, c: Cfg, rel=False):
        super().__init__()
        s.h, s.q, s.kv, s.o = c.heads, nn.Linear(c.d, c.d, bias=False), nn.Linear(c.d, 2 * c.d, bias=False), nn.Linear(c.d, c.d, bias=False)
        s.r, s.rb = c.rel, nn.Parameter(torch.zeros(c.heads, 2 * c.rel + 1)) if rel else None

    def keys(s, m):
        B, K, D = m.shape
        k, v = s.kv(m).view(B, K, 2, s.h, D // s.h).permute(2, 0, 3, 1, 4)
        return k, v

    def forward(s, x, kv, mask=None):
        """mask: True = får ses. x [B,Q,D]"""
        B, Q, D = x.shape
        k, v = kv
        q = s.q(x).view(B, Q, s.h, D // s.h).transpose(1, 2)
        bias = None
        if s.rb is not None:
            K = k.shape[2]
            i = (torch.arange(K)[None] - torch.arange(Q)[:, None]).clamp(-s.r, s.r) + s.r
            bias = s.rb[:, i][None]
        if mask is not None:
            m = (~mask).to(q.dtype) * -1e4
            bias = m if bias is None else bias + m
        w = q @ k.transpose(-1, -2) * (D // s.h) ** -.5
        if bias is not None:
            w = w + bias.to(w.dtype)
        y = w.softmax(-1) @ v
        return s.o(y.transpose(1, 2).reshape(B, Q, D))


class FF(nn.Module):
    def __init__(s, c):
        super().__init__()
        s.a, s.b = nn.Linear(c.d, 2 * c.ff, bias=False), nn.Linear(c.ff, c.d, bias=False)

    def forward(s, x):
        g, h = s.a(x).chunk(2, -1)
        return s.b(F.silu(g) * h)


class Block(nn.Module):
    def __init__(s, c, cross=0, rel=True):
        super().__init__()
        s.n1, s.sa = RMS(c.d), Attn(c, rel)
        s.nx, s.xa = nn.ModuleList(RMS(c.d) for _ in range(cross)), nn.ModuleList(Attn(c) for _ in range(cross))
        s.n2, s.ff, s.drop = RMS(c.d), FF(c), (nn.Dropout(c.drop) if c.drop else (lambda z: z))

    def forward(s, x, mask, mems=(), group=None):
        h = s.n1(x)
        x = x + s.drop(s.sa(h, s.sa.keys(h), mask))
        for n, a, (kv, mm, grouped) in zip(s.nx, s.xa, mems):
            h = n(x)
            if grouped:                                   # delat hem: [B*N,U,D] -> [B,N*U,D]
                BN, U, D = h.shape
                y = a(h.view(group, -1, D), kv, mm).view(BN, U, D)
            else:
                y = a(h, kv, mm)
            x = x + s.drop(y)
        return x + s.drop(s.ff(s.n2(x)))


class Tjelvar(nn.Module):
    def __init__(s, c: Cfg):
        super().__init__()
        s.c = c
        d = c.d
        s.grams = nn.Parameter(torch.randn(c.buckets, c.gram_dim) * .1)
        s.wg, s.wf, s.wn, s.wnorm = nn.Linear(c.gram_dim, d, bias=False), nn.Linear(c.floret_dim, d, bias=False), nn.Linear(21, d, bias=False), RMS(d)
        s.ty, s.dc, s.seg = nn.Embedding(len(TYPES), d), nn.Embedding(len(DCL), d), nn.Embedding(4, d)
        s.ent = nn.ModuleList(Block(c, rel=True) for _ in range(c.ent_layers))
        s.cn, s.kn = RMS(d), RMS(d)
        s.here, s.nohere = nn.Linear(d, d, bias=False), nn.Parameter(torch.zeros(d))
        s.enc = nn.ModuleList(Block(c, cross=1) for _ in range(c.enc_layers))
        s.en = RMS(d)
        s.fix = nn.Parameter(torch.randn(V, d) * .02)
        s.pc, s.pw = nn.Linear(d, d, bias=False), nn.Linear(d, d, bias=False)       # pekare som indata
        s.dec = nn.ModuleList(Block(c, cross=2) for _ in range(c.dec_layers))
        s.dn = RMS(d)
        s.qf, s.qc, s.qw = nn.Linear(d, d, bias=False), nn.Linear(d, d, bias=False), nn.Linear(d, d, bias=False)
        s.kc, s.kw = nn.Linear(d, d, bias=False), nn.Linear(d, d, bias=False)
        s.tau = nn.Parameter(torch.zeros(3))
        for n, p in s.named_parameters():
            if p.dim() == 2 and n not in ("grams", "fix") and "rb" not in n:
                nn.init.normal_(p, std=.02 if "emb" in n else 1 / math.sqrt(p.shape[1]) * .7)
            if n.endswith(("o.weight", "ff.b.weight")):
                p.data *= .3
        for e in (s.ty, s.dc, s.seg):
            nn.init.normal_(e.weight, std=.3)

    # -- delar som också körs var för sig vid inferens
    def words(s, g, f, v):
        n = (g > 0).sum(-1, keepdim=True).clamp(min=1).float()
        x = 0
        if s.c.use_grams:
            e = F.embedding_bag(g, torch.cat([torch.zeros_like(s.grams[:1]), s.grams[1:]]), mode="sum") / n.sqrt()
            if s.training:
                e = e * (torch.rand(len(e), 1) > .1)
            x = x + s.wg(e)
        if s.c.use_floret:
            f = f.float()
            if s.training:
                f = f * (torch.rand(len(f), 1) > .1)
            x = x + s.wf(f)
        return s.wnorm(x + s.wn(num_feats(v)))

    def home(s, wv, cw, ca, ct, cd):
        """-> kandidatvektorer [B,C,D], ordnycklar [B,C*T,D], mask"""
        B, C, W = cw.shape
        D = wv.shape[-1]
        t = s.ty(ct) + s.dc(cd)
        x = torch.cat([(t + s.seg.weight[0])[:, :, None], wv[cw] + s.seg.weight[1], wv[ca] + s.seg.weight[2]], 2)
        m = torch.cat([torch.ones(B, C, 1, dtype=torch.bool), cw > 0, ca > 0], 2)
        T = x.shape[2]
        x, m = x.view(B * C, T, D), m.view(B * C, T)
        # packa bort utfyllnad och kör korta och långa namn var för sig
        ln = torch.where(ct.reshape(-1) > 0, m.sum(1), 1)
        pk = (~m).long().argsort(dim=1, stable=True)
        x = torch.gather(x, 1, pk[..., None].expand(-1, -1, D))
        order, out = ln.argsort(), []
        for ch in order.chunk(4):
            L = int(ln[ch].max())
            y, mk = x[ch, :L], (torch.arange(L)[None] < ln[ch, None])
            for b in s.ent:
                y = b(y, mk[:, None, None])
            out.append(F.pad(y, (0, 0, 0, T - L)))
        inv = torch.empty_like(order)
        inv[order] = torch.arange(len(order))
        x = torch.cat(out)[inv]
        nw = (cw > 0).sum(2).view(-1, 1)
        m = (torch.arange(T)[None] >= 1) & (torch.arange(T)[None] <= nw) & (ct.reshape(-1, 1) > 0)
        cv = s.cn(x[:, 0]).view(B, C, D)
        mem, m = (x + x[:, :1])[:, 1:1 + W].reshape(B, C * W, D), m[:, 1:1 + W].reshape(B, C * W)
        K = int(m.sum(1).max())                           # packa: bara riktiga namnord blir nycklar
        ix = m.float().topk(K, 1, sorted=False).indices.sort(1).values
        return cv, s.kn(torch.gather(mem, 1, ix[..., None].expand(-1, -1, D))), torch.gather(m, 1, ix)

    def encode(s, wv, u, here, cv, mem, mm):
        """u [B,N,U] -> tillstånd [B*N, 1+U, D]"""
        B, N, U = u.shape
        D = wv.shape[-1]
        hv = torch.where((here >= 0)[..., None], s.here(torch.gather(cv, 1, here.clamp(min=0)[..., None].expand(-1, -1, D))), s.nohere)
        x = torch.cat([(hv + s.seg.weight[3])[:, :, None], wv[u]], 2).view(B * N, U + 1, D)
        um = torch.cat([torch.ones(B, N, 1, dtype=torch.bool), u > 0], 2).view(B * N, U + 1)
        for b in s.enc:
            x = b(x, um[:, None, None], [(b.xa[0].keys(mem), mm[:, None, None], True)], B)
        return s.en(x), um

    def decode(s, yin, enc, um, cv, cm, B, N):
        """yin: indexvektorer [B*N,T,D] -> logits [B*N,T,V+C+U]"""
        T = yin.shape[1]
        x = yin
        causal = torch.ones(T, T, dtype=torch.bool).tril()[None, None]
        for b in s.dec:
            x = b(x, causal, [(b.xa[0].keys(enc), um[:, None, None], False), (b.xa[1].keys(cv), cm[:, None, None], True)], B)
        x = s.dn(x)
        D = x.shape[-1]
        k = s.tau.exp() / math.sqrt(D)
        lf = s.qf(x) @ s.fix.t() * k[0] * 4
        lc = (s.qc(x).view(B, N * T, D) @ s.kc(cv).transpose(1, 2) * k[1]).view(B * N, T, -1)
        lw = s.qw(x) @ s.kw(enc[:, 1:]).transpose(1, 2) * k[2]
        lc = lc.masked_fill(~cm.repeat_interleave(N, 0)[:, None], -1e4)
        lw = lw.masked_fill(~um[:, None, 1:], -1e4)
        return torch.cat([lf.float(), lc.float(), lw.float()], -1)

    def inputs(s, y, enc, cv, N):
        """Föregående symbol -> indatavektor (fast symbol, kandidat eller ord)."""
        BN, T = y.shape
        C, D = cv.shape[1], cv.shape[2]
        tab = torch.cat([s.fix[None].expand(BN, -1, -1), s.pc(cv).repeat_interleave(N, 0), s.pw(enc[:, 1:])], 1)
        return torch.gather(tab, 1, y[..., None].expand(-1, -1, D))

    def forward(s, tab, b):
        g, f, v = tab
        wv = s.words(g, f, v)
        cv, mem, mm = s.home(wv, b["cw"], b["ca"], b["ct"], b["cd"])
        B, N, U = b["u"].shape
        enc, um = s.encode(wv, b["u"], b["here"], cv, mem, mm)
        y = b["y"].view(B * N, -1)
        yin = torch.cat([torch.ones_like(y[:, :1]), y[:, :-1]], 1)
        lg = s.decode(s.inputs(yin, enc, cv, N), enc, um, cv, b["ct"] > 0, B, N)
        return lg, y


def loss_fn(lg, y):
    m = y > 0
    l = F.cross_entropy(lg[m], y[m], reduction="none")
    ok = ((lg.argmax(-1) == y) | ~m).all(-1)
    return l.sum() / m.sum(), ok.float().mean()
