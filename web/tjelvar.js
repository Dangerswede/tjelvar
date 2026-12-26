// Tjelvar i webbläsaren: samma textkod, transformer och grammatik som i Home Assistant, i ren JavaScript.
"use strict";
const T = (() => {
  // ---------- text ----------
  const UN = { noll: 0, en: 1, ett: 1, två: 2, tre: 3, fyra: 4, fem: 5, sex: 6, sju: 7, åtta: 8, nio: 9 };
  const TE = { tio: 10, elva: 11, tolv: 12, tretton: 13, fjorton: 14, femton: 15, sexton: 16, sjutton: 17, arton: 18, nitton: 19 };
  const TI = { tjugo: 20, tjugi: 20, trettio: 30, tretti: 30, fyrtio: 40, förti: 40, fyrti: 40, femtio: 50, femti: 50, sextio: 60, sexti: 60, sjuttio: 70, sjutti: 70, åttio: 80, åtti: 80, nittio: 90, nitti: 90 };
  const alt = d => Object.keys(d).sort((a, b) => b.length - a.length).join("|");
  const NUM = new RegExp(`^(?:(?<th>${alt(UN)})?(?<t>tusen))?(?:(?<hu>${alt(UN)})?(?<h>hundra))?(?:(?<at>${alt(TI)})(?<au>${alt(UN)})?|(?<ax>${alt({ ...TE, ...UN })}))?$`);
  function wordNumber(w) {
    if (/^\d+(?:[.,]\d+)?$/.test(w)) return parseFloat(w.replace(",", "."));
    const m = w && NUM.exec(w); if (!m) return null;
    const g = m.groups; let v = 0;
    if (g.t) v += 1000 * (g.th ? UN[g.th] : 1);
    if (g.h) v += 100 * (g.hu ? UN[g.hu] : 1);
    if (g.at) v += TI[g.at] + (g.au ? UN[g.au] : 0); else if (g.ax) v += { ...TE, ...UN }[g.ax];
    return v;
  }
  const fmt = v => String(v);
  function tokenize(s) {
    const raw = [];
    for (const m of s.matchAll(/\d+(?:[.,]\d+)?(?![a-zåäö0-9])|[a-zåäöé]+(?:-[a-zåäöé]+)+(?![0-9a-zåäöé])|[\p{L}\p{N}]+(?::[a-zåäö]+)?|[%°,]/giu)) {
      let w = m[0].toLowerCase();
      if (w === "%") w = "procent"; else if (w === "°") w = "grader"; else if (/[:-]/.test(w)) w = w.replace(/[:-]/g, "");
      raw.push({ text: w, start: m.index, end: m.index + m[0].length, num: wordNumber(w) });
    }
    const dig = t => /^\d/.test(t.text), out = [];
    for (let i = 0; i < raw.length;) {
      const t = raw[i];
      if (t.num !== null && !dig(t)) {
        let j = i, val = t.num, jn = t.text;
        for (let k = i + 1; k < Math.min(i + 6, raw.length); k++) {
          if (raw[k].num === null || dig(raw[k])) break;
          jn += raw[k].text; const n = wordNumber(jn); if (n !== null) { j = k; val = n; }
        }
        if (j > i || !["en", "ett"].includes(t.text)) { out.push({ text: fmt(val), start: t.start, end: raw[j].end, num: val }); i = j + 1; continue; }
      }
      out.push(t); i++;
    }
    const res = [];
    for (let i = 0; i < out.length;) {
      if (i + 2 < out.length && out[i + 1].text === "komma" && out[i].num !== null && out[i + 2].num !== null && out[i + 2].num < 10) {
        const v = out[i].num + out[i + 2].num / 10; res.push({ text: fmt(v), start: out[i].start, end: out[i + 2].end, num: v }); i += 3;
      } else res.push(out[i++]);
    }
    return res;
  }
  function nameWords(name, limit = 8) {
    const s = name.replace(/_/g, " ").replace(/\([^)]*\)|\[[^\]]*\]|\b0x[0-9a-f]+\b/gi, " "), seen = new Set(); let out = [];
    for (const t of tokenize(s)) { if (t.text === "," || (seen.has(t.text) && t.text.length > 1)) continue; seen.add(t.text); out.push(t.text); }
    if (out.length > limit) out = [...out.slice(0, 2), ...out.slice(-(limit - 2))];
    return out.length ? out : ["?"];
  }
  const PH = [[/^(?:lj|hj|gj|dj)/g, "j"], [/ck/g, "k"], [/q/g, "k"], [/c(?=[eiyäö])/g, "s"], [/c/g, "k"], [/x/g, "ks"], [/z/g, "s"], [/w/g, "v"], [/ph/g, "f"], [/th/g, "t"], [/[éèë]/g, "e"],
    [/(?<=[aeiouåäö])y(?=[aeiouåäö])/g, "j"], [/(?<=[bdfghjklmnprstv])y(?=[aeiouåäö])/g, "j"], [/nd$/g, "n"], [/rn$/g, "ren"], [/(.)\1+/g, "$1"]];
  const phonetic = w => PH.reduce((a, [r, b]) => a.replace(r, b), w);
  // MurmurHash3 x64 128
  const M = (1n << 64n) - 1n, C1 = 0x87C37B91114253D5n, C2 = 0x4CF5AD432745937Fn, enc = new TextEncoder();
  const rot = (x, r) => ((x << r) | (x >> (64n - r))) & M;
  const mix = k => { k ^= k >> 33n; k = k * 0xFF51AFD7ED558CCDn & M; k ^= k >> 33n; k = k * 0xC4CEB9FE1A85EC53n & M; return k ^ (k >> 33n); };
  const le = (d, a, b) => { let v = 0n; for (let i = b - 1; i >= a; i--) v = (v << 8n) | BigInt(d[i]); return v; };
  function murmur(str, seed) {
    const d = enc.encode(str), n = d.length; let h1 = BigInt(seed), h2 = h1; const e = Math.floor(n / 16) * 16;
    for (let i = 0; i < e; i += 16) {
      const k1 = le(d, i, i + 8), k2 = le(d, i + 8, i + 16);
      h1 ^= rot(k1 * C1 & M, 31n) * C2 & M; h1 = ((rot(h1, 27n) + h2) * 5n + 0x52DCE729n) & M;
      h2 ^= rot(k2 * C2 & M, 33n) * C1 & M; h2 = ((rot(h2, 31n) + h1) * 5n + 0x38495AB5n) & M;
    }
    if (n - e > 8) h2 ^= rot(le(d, e + 8, n) * C2 & M, 33n) * C1 & M;
    if (n > e) h1 ^= rot(le(d, e, Math.min(e + 8, n)) * C1 & M, 31n) * C2 & M;
    h1 ^= BigInt(n); h2 ^= BigInt(n); h1 = (h1 + h2) & M; h2 = (h2 + h1) & M; h1 = mix(h1); h2 = mix(h2); h1 = (h1 + h2) & M; return h1;
  }
  const U32 = 0xFFFFFFFFn;
  function floretRows(w) {
    const k = [...`<${w}>`], g = [k.join("")]; for (const n of [4, 5]) for (let i = 0; i + n <= k.length; i++) g.push(k.slice(i, i + n).join(""));
    return g.flatMap(x => { const h = murmur(x, 2166136261); return [Number((h & U32) % 50000n), Number((h >> 32n) % 50000n)]; });
  }
  function gramIds(w, B) {
    const k = [...`<${w}>`], p = [...`[${phonetic(w)}]`], g = new Set([k.join(""), "~" + p.join("")]);
    for (const n of [3, 4, 5]) for (let i = 0; i + n <= k.length; i++) g.add(k.slice(i, i + n).join(""));
    for (const n of [2, 3, 4]) for (let i = 0; i + n <= p.length; i++) g.add("~" + p.slice(i, i + n).join(""));
    return [...g].map(x => 1 + Number(murmur(x, 7) % BigInt(B - 1))).sort((a, b) => a - b).slice(0, 56);
  }
  // ---------- matematik ----------
  const F = Float32Array;
  function matmulT(x, n, W, rows, cols) {              // x [n,cols] · Wᵀ -> [n,rows]
    const o = new F(n * rows);
    for (let i = 0; i < n; i++) for (let r = 0; r < rows; r++) {
      let s = 0, a = i * cols, b = r * cols; const e = b + cols - 3;
      for (; b < e; a += 4, b += 4) s += x[a] * W[b] + x[a + 1] * W[b + 1] + x[a + 2] * W[b + 2] + x[a + 3] * W[b + 3];
      for (; b < r * cols + cols; a++, b++) s += x[a] * W[b];
      o[i * rows + r] = s;
    }
    return o;
  }
  const add = (a, b) => { for (let i = 0; i < a.length; i++) a[i] += b[i]; return a; };

  class Model {
    constructor(buf) {
      const n = new DataView(buf).getUint32(0, true), H = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n)));
      this.cfg = H.cfg; this.sch = H.schema; this.w = {}; this.sh = {};
      const at = 4 + n + ((4 - (n % 4)) % 4);
      for (const [k, t] of Object.entries(H.t)) {
        this.sh[k] = t.s;
        const N = t.s.reduce((a, b) => a * b, 1);
        if (t.q) {
          const q = new Int8Array(buf, at + t.o, N), sc = new F(buf, at + t.q, t.s[0]), o = new F(N), c = N / t.s[0];
          for (let r = 0, i = 0; r < t.s[0]; r++) for (let j = 0; j < c; j++, i++) o[i] = q[i] * sc[r];
          this.w[k] = o;
        } else this.w[k] = new F(buf, at + t.o, N);
      }
      this.fl = new Int8Array(buf, at + H.floret.o, H.floret.s[0] * H.floret.s[1]); this.fs = H.floret.step; this.fd = H.floret.s[1];
      this.D = this.cfg.d; this.H = this.cfg.heads; this.wc = new Map();
      this.V = this.sch.fixed.length; this.id = Object.fromEntries(this.sch.fixed.map((t, i) => [t, i]));
    }
    lin(n, x, k) { const [r, c] = this.sh[n + ".weight"]; return matmulT(x, k, this.w[n + ".weight"], r, c); }
    rms(n, x) { const D = this.D, g = this.w[n + ".g"], o = new F(x.length); for (let i = 0; i < x.length; i += D) { let s = 0; for (let j = 0; j < D; j++) s += x[i + j] ** 2; s = 1 / Math.sqrt(s / D + 1e-6); for (let j = 0; j < D; j++) o[i + j] = x[i + j] * s * g[j]; } return o; }
    kv(n, m, k) { return { x: this.lin(n + ".kv", m, k), n: k }; }
    attn(n, x, q, kv, bias, off = 0) {
      const D = this.D, H = this.H, d = D / H, K = kv.n, Q = this.lin(n + ".q", x, q), o = new F(q * D), sc = 1 / Math.sqrt(d), R = this.cfg.rel, rb = bias && this.w[n + ".rb"], a = new F(K);
      for (let i = 0; i < q; i++) for (let h = 0; h < H; h++) {
        let mx = -1e30; const qo = i * D + h * d;
        for (let k = 0; k < K; k++) { let s = 0, ko = k * 2 * D + h * d; for (let j = 0; j < d; j++) s += Q[qo + j] * kv.x[ko + j]; s *= sc; if (rb) s += rb[h * (2 * R + 1) + Math.max(-R, Math.min(R, k - i - off)) + R]; a[k] = s; if (s > mx) mx = s; }
        let z = 0; for (let k = 0; k < K; k++) z += a[k] = Math.exp(a[k] - mx);
        for (let k = 0; k < K; k++) { const p = a[k] / z; if (p < 1e-7) continue; const vo = k * 2 * D + D + h * d; for (let j = 0; j < d; j++) o[qo + j] += p * kv.x[vo + j]; }
      }
      return this.lin(n + ".o", o, q);
    }
    ff(n, x, k) { const y = this.lin(n + ".ff.a", this.rms(n + ".n2", x), k), f = this.cfg.ff, o = new F(k * f); for (let i = 0; i < k; i++) for (let j = 0; j < f; j++) { const g = y[i * 2 * f + j]; o[i * f + j] = g / (1 + Math.exp(-g)) * y[i * 2 * f + f + j]; } return this.lin(n + ".ff.b", o, k); }
    word(w) {
      let v = this.wc.get(w); if (v) return v;
      const D = this.D, num = wordNumber(w), nf = new F(21);
      if (num !== null) { nf[0] = 1; nf[1] = Math.log1p(num) / 8; nf[2] = Math.min(num / 100, 1); nf[3] = num % 1 > 0 ? 1 : 0; if (Number.isInteger(num) && num <= 10) nf[4 + num] = 1; [[10, 17], [17, 26], [26, 60], [60, 100], [100, 1000], [1000, 1e9]].forEach(([a, b], i) => nf[15 + i] = num > a && num <= b ? 1 : 0); }
      const x = this.lin("wn", nf, 1), G = this.cfg.gram_dim, ge = new F(G), ids = gramIds(w, this.cfg.buckets), gw = this.w.grams;
      for (const i of ids) for (let j = 0; j < G; j++) ge[j] += gw[i * G + j];
      for (let j = 0; j < G; j++) ge[j] /= Math.sqrt(ids.length);
      add(x, this.lin("wg", ge, 1));
      if (this.cfg.use_floret) { const fe = new F(this.fd), rs = floretRows(w); for (const r of rs) for (let j = 0; j < this.fd; j++) fe[j] += this.fl[r * this.fd + j]; for (let j = 0; j < this.fd; j++) fe[j] *= this.fs / rs.length; add(x, this.lin("wf", fe, 1)); }
      v = this.rms("wnorm", x); this.wc.set(w, v); return v;
    }
    setHome(h) {
      const D = this.D, W = this.w, C = h.cands.length, cv = new F(C * D), keys = [], seg = W["seg.weight"];
      h.cands.forEach((c, ci) => {
        const nm = c.words.slice(0, 8), ar = c.area && c.kind === "entity" ? nameWords(c.area).slice(0, 2) : [], n = 1 + nm.length + ar.length; let x = new F(n * D);
        for (let j = 0; j < D; j++) x[j] = W["ty.weight"][c.type * D + j] + W["dc.weight"][c.dc * D + j] + seg[j];
        nm.forEach((w, i) => { const v = this.word(w); for (let j = 0; j < D; j++) x[(1 + i) * D + j] = v[j] + seg[D + j]; });
        ar.forEach((w, i) => { const v = this.word(w); for (let j = 0; j < D; j++) x[(1 + nm.length + i) * D + j] = v[j] + seg[2 * D + j]; });
        for (let i = 0; i < this.cfg.ent_layers; i++) { const p = "ent." + i, y = this.rms(p + ".n1", x); add(x, this.attn(p + ".sa", y, n, this.kv(p + ".sa", y, n), true)); add(x, this.ff(p, x, n)); }
        cv.set(x.subarray(0, D), ci * D);
        for (let i = 1; i <= nm.length; i++) { const k = new F(D); for (let j = 0; j < D; j++) k[j] = x[i * D + j] + x[j]; keys.push(k); }
      });
      this.home = h; this.cv = this.rms("cn", cv); this.C = C;
      const m = new F(keys.length * D); keys.forEach((k, i) => m.set(k, i * D)); const mem = this.rms("kn", m);
      this.mkv = Array.from({ length: this.cfg.enc_layers }, (_, i) => this.kv(`enc.${i}.xa.0`, mem, keys.length));
      this.ckv = Array.from({ length: this.cfg.dec_layers }, (_, i) => this.kv(`dec.${i}.xa.1`, this.cv, C));
      this.ck = this.lin("kc", this.cv, C); this.cin = this.lin("pc", this.cv, C);
    }
    parse(text, here) {
      const toks = tokenize(text).slice(0, 39), D = this.D, W = this.w, V = this.V, C = this.C;
      if (!toks.length) return { frames: [{ intent: "unknown", targets: [], excl: [], slots: {} }], pmin: 1, toks, trace: [] };
      const n = toks.length + 1, a = here ? this.home.cands.findIndex(c => c.kind === "area" && c.refs[0] === here) : -1, x = new F(n * D), seg = W["seg.weight"];
      x.set(a < 0 ? W.nohere : this.lin("here", this.cv.subarray(a * D, a * D + D), 1), 0); for (let j = 0; j < D; j++) x[j] += seg[3 * D + j];
      toks.forEach((t, i) => x.set(this.word(t.text), (i + 1) * D));
      for (let i = 0; i < this.cfg.enc_layers; i++) { const p = "enc." + i, h = this.rms(p + ".n1", x); add(x, this.attn(p + ".sa", h, n, this.kv(p + ".sa", h, n), true)); add(x, this.attn(p + ".xa.0", this.rms(p + ".nx.0", x), n, this.mkv[i])); add(x, this.ff(p, x, n)); }
      const enc = this.rms("en", x), ew = enc.subarray(D), U = n - 1, L = this.cfg.dec_layers, ekv = Array.from({ length: L }, (_, i) => this.kv(`dec.${i}.xa.0`, enc, n)), wk = this.lin("kw", ew, U), win = this.lin("pw", ew, U);
      const cache = Array.from({ length: L }, () => ({ x: new F(0), n: 0 })), k = [...W.tau].map(v => Math.exp(v) / Math.sqrt(D)), gr = new Grammar(this, C, U, toks), ids = [], trace = []; let t = this.id["<bos>"], pmin = 1;
      for (let st = 0; st < 48; st++) {
        const y = new F(t < V ? W.fix.subarray(t * D, t * D + D) : t < V + C ? this.cin.subarray((t - V) * D, (t - V + 1) * D) : win.subarray((t - V - C) * D, (t - V - C + 1) * D));
        for (let i = 0; i < L; i++) {
          const p = "dec." + i, h = this.rms(p + ".n1", y), nk = this.kv(p + ".sa", h, 1), c = cache[i], m = new F(c.x.length + nk.x.length); m.set(c.x); m.set(nk.x, c.x.length); c.x = m; c.n++;
          add(y, this.attn(p + ".sa", h, 1, c, true, st)); add(y, this.attn(p + ".xa.0", this.rms(p + ".nx.0", y), 1, ekv[i])); add(y, this.attn(p + ".xa.1", this.rms(p + ".nx.1", y), 1, this.ckv[i])); add(y, this.ff(p, y, 1));
        }
        const z = this.rms("dn", y), lf = matmulT(this.lin("qf", z, 1), 1, W.fix, V, D), lc = matmulT(this.lin("qc", z, 1), 1, this.ck, C, D), lw = matmulT(this.lin("qw", z, 1), 1, wk, U, D), lg = new F(V + C + U);
        for (let i = 0; i < V; i++) lg[i] = lf[i] * k[0] * 4; for (let i = 0; i < C; i++) lg[V + i] = lc[i] * k[1]; for (let i = 0; i < U; i++) lg[V + C + i] = lw[i] * k[2];
        let mx = -1e30; for (const v of lg) if (v > mx) mx = v; let s = 0; for (const v of lg) s += Math.exp(v - mx);
        let b = -1; for (const i of gr.allowed()) if (b < 0 || lg[i] > lg[b]) b = i; let pr = Math.exp(lg[b] - mx) / s;
        if (ids.length === 1 && this.sch.fixed[ids[0]] === "q" && (b === this.id["<eos>"] || (b >= V && b < V + C))) {   // två givare för samma sak räknas ihop
          let m = 0, e = V; for (let i = V; i < V + C; i++) { m += Math.exp(lg[i] - mx) / s; if (lg[i] > lg[e]) e = i; }
          if (m > Math.exp(lg[this.id["<eos>"]] - mx) / s) { b = e; pr = Math.max(m, Math.exp(lg[b] - mx) / s); }
        }
        pmin = Math.min(pmin, pr); t = b; ids.push(t); trace.push({ id: t, p: pr }); if (t === this.id["<eos>"]) break; gr.push(t);
      }
      return { frames: this.decode(ids, C, toks, text), pmin, toks, trace: trace.map(q => ({ ...q, label: q.id < V ? this.sch.fixed[q.id] : q.id < V + C ? "→ " + this.home.cands[q.id - V].label : "„" + toks[q.id - V - C].text + "”" })) };
    }
    decode(ids, C, toks, src) {
      const V = this.V, w0 = V + C, fx = this.sch.fixed, fr = []; let cur = null, tg = "targets";
      const nums = new Set(this.sch.num), spans = new Set(this.sch.span), val = j => ids[j] < V ? parseFloat(fx[ids[j]].slice(1)) : toks[ids[j] - w0].num;
      for (let i = 0; i < ids.length; i++) {
        const t = ids[i]; if (fx[t] === "<eos>") break;
        if (fx[t] === "<sep>") cur = null;
        else if (!cur) { cur = { intent: fx[t], targets: [], excl: [], same: false, home: false, slots: {} }; tg = "targets"; fr.push(cur); }
        else if (t >= V && t < w0) cur[tg].push(t - V);
        else {
          const nm = fx[t], b = nm.replace(/[<>]/g, "");
          if (nm === "same" || nm === "home") cur[nm] = true; else if (nm === "x") tg = "excl";
          else if (nums.has(t)) { let v = i + 1 < ids.length ? val(++i) : null; if (fx[ids[i + 1]] === "half") { v = (v || 0) + .5; i++; } cur.slots[b] = v; }
          else if (spans.has(t)) { if (i + 2 < ids.length) cur.slots[b] = src.slice(toks[ids[i + 1] - w0].start, toks[ids[i + 2] - w0].end); i += 2; }
          else if (nm.includes(":")) { const [k, v] = nm.split(":"); cur.slots[k] = v; }
        }
      }
      return fr;
    }
  }
  class Grammar {
    constructor(m, C, U, toks) { Object.assign(this, { m, C, U, s: "intent", first: 0, seen: new Set(), nums: toks.flatMap((t, i) => t.num !== null ? [i] : []) }); this.w0 = m.V + C; }
    allowed() {
      const { sch, id } = this.m, r = (a, b) => Array.from({ length: b - a }, (_, i) => a + i);
      if (this.s === "intent") return sch.intent; if (this.s === "num") return [...sch.consts, ...this.nums.map(i => this.w0 + i)];
      if (this.s === "span1") return r(this.w0, this.w0 + this.U); if (this.s === "span2") return r(this.w0 + this.first, this.w0 + this.U);
      const o = [id["<eos>"], id["<sep>"], ...sch.slot.filter(x => !this.seen.has(x)), ...r(this.m.V, this.w0)]; if (this.s === "afternum") o.push(id.half); return o;
    }
    push(t) {
      const { sch, id } = this.m;
      if (this.s === "intent") { this.s = "slot"; this.seen = new Set(); } else if (this.s === "num") this.s = "afternum"; else if (this.s === "span1") { this.first = t - this.w0; this.s = "span2"; } else if (this.s === "span2") this.s = "slot";
      else if (t === id["<sep>"]) this.s = "intent"; else if (sch.num.includes(t)) { this.s = "num"; this.seen.add(t); } else if (sch.span.includes(t)) { this.s = "span1"; this.seen.add(t); } else { if (t < this.m.V) this.seen.add(t); this.s = "slot"; }
    }
  }
  return { Model, tokenize, nameWords, wordNumber, phonetic, floretRows, gramIds };
})();
if (typeof module !== "undefined") module.exports = T;
