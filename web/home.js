// Demohemmet: enheter, tillstånd, åtgärder och svar. Allt här är påhittat och ligger bara i sidan.
"use strict";
const HEM = (() => {
  const ROOMS = { Sovrum: ["i sovrummet", "sovrummet"], Kontor: ["på kontoret", "kontoret"], Badrum: ["i badrummet", "badrummet"], Kök: ["i köket", "köket"], Vardagsrum: ["i vardagsrummet", "vardagsrummet"], Hall: ["i hallen", "hallen"], Utomhus: ["utomhus", "utomhus"] };
  const FLOORS = { Övervåning: ["Sovrum", "Kontor", "Badrum"], Bottenvåning: ["Kök", "Vardagsrum", "Hall"] }, FL = { Övervåning: "på övervåningen", Bottenvåning: "på bottenvåningen" };
  const L = (name, area, on = false, pct = 80) => ({ name, domain: "light", area, on, pct, col: null });
  const S = (name, area, dc, v, unit, say) => ({ name, domain: "sensor", area, dc, v, unit, say });
  const start = () => [L("Taklampa sovrum", "Sovrum"), L("Sänglampa", "Sovrum", true, 40), L("Skrivbordslampa", "Kontor", true, 90), L("Ledlist hylla", "Kontor"), L("Spegelbelysning", "Badrum"), L("Köksö", "Kök", true, 45), L("Ledlist kök", "Kök"), L("Golvlampa", "Vardagsrum", true, 60), L("Fönsterlampa", "Vardagsrum"), L("Hallampa", "Hall"), L("Utelampa", "Utomhus", true, 70),
    { name: "Persienn sovrum", domain: "cover", area: "Sovrum", dc: "blind", open: true }, { name: "Ytterdörr", domain: "lock", area: "Hall", locked: false }, { name: "Dammsugare", domain: "vacuum", area: "Hall", run: null }, ...[["Sovrum", 18], ["Kontor", 20], ["Badrum", 22.5], ["Kök", 21], ["Vardagsrum", 21], ["Hall", 19]].map(([r, t]) => ({ name: "Element " + r.toLowerCase(), domain: "climate", area: r, set: t })),
    { name: "TV", domain: "media_player", area: "Vardagsrum", dc: "tv", on: false, vol: 30 }, { name: "Sonos", domain: "media_player", area: "Kök", dc: "speaker", on: false, vol: 25 },
    S("Termometer sovrum", "Sovrum", "temperature", 17.4, "grader"), S("Termometer kontor", "Kontor", "temperature", 20.1, "grader"), S("Termometer badrum", "Badrum", "temperature", 22.6, "grader"), S("Termometer kök", "Kök", "temperature", 21.3, "grader"), S("Termometer vardagsrum", "Vardagsrum", "temperature", 20.8, "grader"), S("Termometer hall", "Hall", "temperature", 19, "grader"),
    { name: "Fönster kontor", domain: "binary_sensor", area: "Kontor", dc: "window", on: true, yes: "öppet", no: "stängt" }, S("Volvo Laddningsnivå", null, "battery", 64, "procent", "Volvon har 64 procent"), S("Volvo Räckvidd", null, "distance", 247, "kilometer", "Volvon räcker 247 kilometer"), { name: "Volvo Lås", domain: "binary_sensor", area: null, dc: "lock", on: false, yes: "olåst", no: "låst", own: "Volvon" },
    S("Elpris", null, "monetary", 1.12, "kronor per kilowattimme"), S("Diskmaskin Status", "Kök", "enum", "klar", ""), { name: "Inköpslista", domain: "todo", area: null, items: ["smör"] }, { name: "Väder", domain: "weather", area: null }, { name: "Filmkväll", domain: "scene", area: null }];
  const LX = { spara: [] };
  const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s, nf = v => typeof v === "number" ? String(Math.round(v * 10) / 10).replace(".", ",") : v;
  const list = a => { a = [...new Set(a)]; return a.length < 2 ? a[0] || "" : a.slice(0, -1).join(", ") + " och " + a[a.length - 1]; };
  const DEF = { lampa: "lampan", belysning: "belysningen", ledlist: "ledlisten", köksö: "köksön", dammsugare: "dammsugaren", dörr: "dörren", värmepump: "värmepumpen", element: "elementet", termometer: "termometern", persienn: "persiennen", lista: "listan", stjärna: "stjärnan", slinga: "slingan", list: "listen", krona: "kronan", fläkt: "fläkten", tv: "tvn" };
  function title(e) { const w = e.name.split(" "); for (const [i, x] of w.entries()) for (const k in DEF) if (x.toLowerCase().endsWith(k)) { const d = x.toLowerCase().slice(0, -k.length) + DEF[k], rest = w.slice(i + 1).join(" "); return [...w.slice(0, i), d].join(" ").toLowerCase() + (rest ? (ROOMS[cap(rest)] ? " " + ROOMS[cap(rest)][0] : " " + rest) : ""); } return w.length === 1 ? e.name : e.name.toLowerCase(); }
  const place = p => FL[p] || (ROOMS[p] || [p])[0];
  const D0 = { dim: "light", dim_up: "light", dim_down: "light", color: "light", temp: "light", climate_set: "climate", climate_up: "climate", climate_down: "climate", fan_speed: "fan", open: "cover", close: "cover", stop: "cover", setpos: "cover", lock: "lock", unlock: "lock", vac_start: "vacuum", vac_dock: "vacuum", vac_area: "vacuum" };
  for (const m of ["play", "pause", "next", "prev", "vol_set", "vol_up", "vol_down", "mute", "unmute", "play_media"]) D0[m] = "media_player";
  const COL = { white: ["vit", "#fff6e6"], red: ["röd", "#ff4a3d"], green: ["grön", "#3ecf72"], blue: ["blå", "#4b7bff"], yellow: ["gul", "#ffd83d"], orange: ["orange", "#ff8a2b"], purple: ["lila", "#a05bff"], pink: ["rosa", "#ff7ab8"], turquoise: ["turkos", "#2fd6cf"], brown: ["brun", "#a8693d"] };
  const KEL = { warm: ["varmvitt", "#ffc56b"], neutral: ["neutralvitt", "#fff0d2"], cool: ["kallvitt", "#dcecff"] };
  class Home {
    constructor(m) { this.m = m; this.ents = start(); this.last = null; this.wait = null; this.build(); }
    build() {
      const { types, dcl } = this.m.sch, al = {};
      this.cands = [...Object.keys(ROOMS).map(a => ({ kind: "area", words: T.nameWords(a), type: types.indexOf("area"), dc: 0, area: a, refs: [a], label: a })), ...Object.keys(FLOORS).map(f => ({ kind: "floor", words: T.nameWords(f), type: types.indexOf("floor"), dc: 0, area: null, refs: [f], label: f })),
        ...this.ents.map(e => ({ kind: "entity", words: T.nameWords(e.name), type: Math.max(types.indexOf(e.domain), 0), dc: Math.max(dcl.indexOf(e.dc || ""), 0), area: e.area, refs: [e], label: e.name }))];
      this.m.setHome({ cands: this.cands });
    }
    temp(r) { return this.ents.find(e => e.area === r && e.dc === "temperature"); }
    heat(r) { return this.ents.find(e => e.area === r && e.domain === "climate"); }
    tick() {                                                    // rummen värms och svalnar, mycket fortare än på riktigt
      let ch = false;
      for (const r in ROOMS) { const t = this.temp(r), h = this.heat(r); if (t && h && Math.abs(h.set - t.v) > .04) { t.v = Math.round((t.v + Math.sign(h.set - t.v) * Math.min(.1, Math.abs(h.set - t.v))) * 100) / 100; ch = true; } }
      return ch;
    }
    snap() { return new Map(this.ents.map(e => [e, e.domain === "light" ? (e.on ? Math.round(e.pct) : 0) : e.domain === "climate" ? e.set : e.domain === "media_player" ? (e.on ? e.vol : 0) : e.domain === "cover" ? (e.open ? "uppe" : "nere") : e.domain === "lock" ? (e.locked ? "låst" : "olåst") : e.domain === "vacuum" ? (e.run === null ? "i dockan" : "städar") : e.domain === "todo" ? e.items.length : ["switch", "fan"].includes(e.domain) ? (e.on ? "på" : "av") : null])); }
    diff(a) { const u = { light: " %", climate: "°", media_player: " %" }, b = this.snap(), o = []; for (const [e, v] of b) if (v !== null && a.has(e) && a.get(e) !== v) o.push(`${e.name} ${nf(a.get(e))} → ${nf(v)}${u[e.domain] || ""}`); return o; }
    pick(f, act, here) {                                        // ramar -> enheter
      const cs = f.targets.map(i => this.cands[i]), ents = cs.filter(c => c.kind === "entity").map(c => c.refs[0]), pl = cs.filter(c => c.kind !== "entity").map(c => c.refs[0]), ar = pl.flatMap(p => FLOORS[p] || [p]), d = f.slots.d || D0[act], dc = f.slots.dc;
      const ok = e => ["which", "all", "count"].includes(act) ? (dc ? e.domain === "binary_sensor" && e.dc === dc || e.domain === "cover" && e.dc === dc : e.domain === d) : act === "measure" ? e.dc === dc : d === "all" ? ["light", "media_player"].includes(e.domain) : e.domain === d;
      if (ents.length) return { es: ents, scope: "entity", pl };
      if (act === "vac_area") return { es: this.ents.filter(e => e.domain === "vacuum"), scope: "area", pl: pl.length ? pl : [here] };
      if (f.same && this.last) return this.last.tgt;
      if (ar.length) return { es: this.ents.filter(e => ar.includes(e.area) && ok(e)), scope: "area", pl };
      const q = ["which", "all", "count", "measure"].includes(act);
      if (f.home || q) return { es: this.ents.filter(ok), scope: "home", pl: [] };
      const h = this.ents.filter(e => e.area === here && ok(e)); if (h.length) return { es: h, scope: "area", pl: [here] };
      if (d === "light" || !d) return { es: [], scope: "area", pl: [here] };
      return { es: this.ents.filter(ok), scope: "home", pl: [] };
    }
    run(frames, here, text) {
      const out = []; for (const f of frames) out.push(this.one(f, here, text));
      let s = ""; out.filter(Boolean).forEach((p, i, a) => { p = p.replace(/\.$/, ""); if (!i) { s = p; return; } const m = !p.startsWith("Jag") && /^(.+?) (är (?:på|nu) .+)/.exec(p), b4 = a[i - 1].toLowerCase(); if (m && b4.includes(m[1].toLowerCase())) p = (m[1].includes(" och ") ? "de " : "den ") + m[2]; else if (m && m[1].startsWith("Ljuset ") && b4.includes(m[1].slice(7).toLowerCase())) p = "ljuset " + m[2]; const pre = ["Jag har ", "Jag "].find(x => p.startsWith(x) && a[i - 1].startsWith(x)); p = pre ? p.slice(pre.length) : p[0].toLowerCase() + p.slice(1); s += (i < a.length - 1 ? ", " : " och ") + p; });
      return s + (/[.!?]$/.test(s) ? "" : ".");
    }
    one(f, here, text) {
      let a = f.intent; const v = f.slots.v, s = f.slots;
      const say = { greet: "Hej! Vad kan jag göra?", thanks: "Varsågod!", who: "Jag heter Tjelvar, som han som enligt Gutasagan kom till Gotland med elden.", help: "Lampor, värme, dörrar, musik, dammsugare, timers, listor och frågor om hemmet.", how: "Bara bra, alla lampor i behåll.", joke: "Min dammsugare säger att jobbet suger. Jag sa att det är hela poängen.", night: "God natt!", morning: "God morgon!", nevermind: "Okej.", yes: "Okej!", no: "Okej.", unknown: "Det är inget om hemmet. I Home Assistant går den frågan vidare till din stora modell." };
      if (say[a]) return say[a];
      const now = new Date();
      if (a === "time") return `Klockan är ${now.getHours()}.${String(now.getMinutes()).padStart(2, "0")}`;
      if (a === "date") return "Det är " + now.toLocaleDateString("sv-SE", { weekday: "long", day: "numeric", month: "long" });
      if (a === "weather") return s.day === "tomorrow" ? "Det blir snö imorgon, mellan −4 och 1 grader (påhittat väder)" : "Det är molnigt och 1,2 grader ute (påhittat väder)";
      if (s.miss) return `Jag hittar inget som heter ${s.miss} här hemma`;
      if (a.startsWith("timer")) { const d = [[s.h, "timme", "timmar"], [s.m, "minut", "minuter"], [s.s, "sekund", "sekunder"]].filter(x => x[0]).map(([n, x, y]) => `${n} ${n === 1 ? x : y}`); return a === "timer_start" ? (s.cmd ? `Om ${list(d)} gör jag det här: ${s.cmd}` : `Timer${s.n ? " för " + s.n.replace(/timern?$/, "") : ""} på ${list(d)}`) : a === "timer_status" ? "Ingen timer är igång i demon" : "Klart"; }
      if (a.startsWith("list")) { const l = this.ents.find(e => e.domain === "todo"), i = s.i; if (a === "list_add") { l.items.push(i); return `Jag har lagt till ${i}`; } if (a === "list_show") return l.items.length ? "På listan finns " + list(l.items) : "Listan är tom"; const k = l.items.findIndex(x => x.toLowerCase().includes((i || "").toLowerCase())); if (k < 0) return `${cap(i)} står inte på listan`; l.items.splice(k, 1); return `Jag har tagit bort ${i}`; }
      if (a === "broadcast") return `Ropar ut: ${s.msg}`;
      if (a === "repeat" || a === "up" || a === "down") {
        if (!this.last) return "Jag vet inte vad du syftar på än. Säg till exempel släck i köket först";
        const p = this.last, fam = p.act.startsWith("climate") || p.act === "measure" ? "climate" : p.act.startsWith("vol") || D0[p.act] === "media_player" ? "vol" : "dim";
        f = a === "repeat" ? { ...f, intent: p.act, slots: { ...p.slots, d: p.slots.d || (p.tgt.es[0] || {}).domain, ...s } } : { ...f, same: !f.targets.length }; a = a === "repeat" ? p.act : `${fam}_${a}`;
      }
      const t = this.pick(f, a, here), x = f.excl.map(i => this.cands[i]); let es = t.es; const sl = f.slots;
      if (x.length) { const xe = new Set(x.filter(c => c.kind === "entity").map(c => c.refs[0])), xa = new Set(x.filter(c => c.kind !== "entity").flatMap(c => FLOORS[c.refs[0]] || c.refs)); es = es.filter(e => !xe.has(e) && !xa.has(e.area)); }
      const pl = t.scope === "home" ? "i hela huset" : t.scope === "area" ? list(t.pl.map(place)) : "", nm = list(es.slice(0, 4).map(title)), tg = t.scope === "entity" ? nm : "ljuset " + pl, ut = x.length ? " utom " + list(x.map(c => c.kind === "entity" ? title(c.refs[0]) : place(c.refs[0]))) : "";
      this.last = { act: a, slots: sl, tgt: { ...t, es } };
      if (a === "q") return es.map(e => this.read(e)).join(" och ") || "Den uppgiften finns inte i hemmet";
      if (a === "measure") { const y = es.filter(e => typeof e.v === "number"); if (!y.length) return `Jag har ingen sådan sensor ${pl}`; const m = y.reduce((q, e) => q + e.v, 0) / y.length; return `Det är ${nf(m)} grader ${t.scope === "home" ? "inne" : pl}`; }
      if (["which", "all", "count"].includes(a)) {
        const lit = e => e.domain === "cover" ? e.open : e.domain === "lock" ? !e.locked : e.on, st = sl.st, pos = ["on", "open", "unlocked"].includes(st), hit = es.filter(e => !!lit(e) === pos), k = sl.dc === "window" ? ["fönster", pos ? "öppna" : "stängda", "öppet"] : es[0] && es[0].domain === "light" ? ["lampor", pos ? "tända" : "släckta", "tänd"] : ["saker", pos ? "på" : "av", "på"];
        if (a === "count") return `${hit.length} ${k[0]} är ${k[1]} ${pl}`;
        if (a === "all") { const no = es.filter(e => !hit.includes(e)); return no.length ? `Nej, ${list(no.map(title))} är inte ${no.length > 1 ? k[1] : k[1].replace(/a$/, "")}` : `Ja, alla ${k[0]} är ${k[1]}`; }
        return hit.length ? cap(list(hit.map(title))) + ` är ${hit.length > 1 ? k[1] : st === "on" && k[0] === "lampor" ? "tänd" : k[2]}` : `Nej, inga ${k[0]} är ${k[1]} ${pl}`;
      }
      if (!es.length) return `Jag hittar inget sådant ${pl}`;
      const li = es.filter(e => e.domain === "light");
      if (a === "on" && li.length && li.length === es.length && /m[öo]rk/i.test(text)) return this.level("dim_up", li, null, tg, pl);      // "det är mörkt i köket": mer ljus, även om något redan lyser
      if (a === "on" || a === "off" || a === "toggle") { if (es[0].domain === "scene") return `Kör ${es[0].name}`; es.forEach(e => { if (e.domain === "vacuum") e.run = a === "on" ? "" : null; else e.on = a === "toggle" ? !e.on : a === "on"; }); const w = es.every(e => e.domain === "light") ? ["tänt", "släckt"] : ["satt på", "stängt av"]; return `Jag har ${w[a === "off" ? 1 : 0]} ${t.scope === "entity" ? nm : pl}${ut}`; }
      if (a === "dim") { li.forEach(e => { e.on = v > 0; e.pct = v; }); return `${cap(tg)} är på ${nf(v)} procent`; }
      if (a === "dim_up" || a === "dim_down") return this.level(a, li, v, tg, pl);
      if (a === "color") { li.forEach(e => { e.on = true; e.col = COL[sl.c][1]; }); return `Jag bytte färg på ${tg} till ${COL[sl.c][0]}`; }
      if (a === "temp") { const k = KEL[sl.k] || [`${sl.k} kelvin`, sl.k > 4500 ? KEL.cool[1] : sl.k > 3200 ? KEL.neutral[1] : KEL.warm[1]]; li.forEach(e => { e.on = true; e.col = k[1]; }); return `${cap(tg)} är nu ${k[0]}`; }
      if (a === "open" || a === "close" || a === "setpos") { es.forEach(e => e.open = a === "open" || v > 0); return `${a === "close" ? "Stänger" : "Öppnar"} ${nm}`; }
      if (a === "lock" || a === "unlock") { es.forEach(e => e.locked = a === "lock"); return a === "lock" ? `Jag har låst ${nm}` : `Jag har låst upp ${nm}. Hemma hos dig frågar jag först`; }
      if (a.startsWith("climate")) { const up = a === "climate_up", d = v || 1; es.forEach(e => e.set = Math.max(5, Math.min(30, a === "climate_set" ? v : e.set + (up ? d : -d)))); const w = t.scope === "entity" ? list(es.map(e => place(e.area))) : pl, one = es.every(e => e.set === es[0].set); return one ? `Värmen ${w} är ställd på ${nf(es[0].set)} grader` : `Jag ${up ? "höjde" : "sänkte"} värmen ${w} med ${nf(d)} ${d === 1 ? "grad" : "grader"}`; }
      if (a.startsWith("vol")) { es.forEach(e => e.vol = a === "vol_set" ? v : Math.max(0, Math.min(100, e.vol + (a === "vol_up" ? 1 : -1) * (v || 10)))); return `Volymen är ${nf(es[0].vol)} procent`; }
      if (a === "play_media") { es[0].on = true; es[0].song = sl.q; return `Spelar ${sl.q} ${es[0].area ? place(es[0].area) : ""}`; }
      if (D0[a] === "media_player") { es.forEach(e => { if (a === "play") e.on = true; if (a === "pause") { e.on = false; e.song = null; } }); return { play: "Musiken spelar", pause: "Musiken är pausad", next: "Nästa låt", prev: "Förra låten", mute: "Ljudet är av", unmute: "Ljudet är på" }[a]; }
      if (a.startsWith("vac")) { const e = this.ents.find(q => q.domain === "vacuum"); e.run = a === "vac_dock" ? null : a === "vac_area" ? t.pl[0] : ""; return a === "vac_dock" ? "Dammsugaren åker hem" : `Dammsugaren städar ${a === "vac_area" ? pl : "hela huset"}`; }
      return "Klart";
    }
    level(a, li, v, tg, pl) {
      const lit = li.filter(e => e.on), avg = x => Math.round(x.reduce((q, e) => q + e.pct, 0) / x.length), T = tg[0].toUpperCase() + tg.slice(1);
      if (a === "dim_down") { if (!lit.length) return pl ? `Det är redan släckt ${pl}` : `${T} är redan släckt`; lit.forEach(e => e.pct = Math.max(1, e.pct - (v || 25))); return `Jag sänkte ${tg} till ${avg(lit)} procent`; }
      const room = lit.filter(e => e.pct < 100); if (room.length) { room.forEach(e => e.pct = Math.min(100, e.pct + (v || 25))); return `Jag höjde ${tg} till ${avg(lit)} procent`; }
      const dark = li.filter(e => !e.on); if (dark.length) { dark.forEach(e => { e.on = true; e.pct = lit.length ? 80 : 60; }); return lit.length ? `Jag tände ${list(dark.map(title))} också` : `Jag har tänt ${pl || tg}`; }
      return `${T} är redan på max`;
    }
    read(e) {
      const n = cap(title(e));
      if (e.say) return e.say; if (e.domain === "light") return `${n} är ${e.on ? `tänd på ${nf(e.pct)} procent` : "släckt"}`; if (e.domain === "lock") return `${n} är ${e.locked ? "låst" : "olåst"}`;
      if (e.domain === "binary_sensor") return `${e.own || n} är ${e.on ? e.yes : e.no}`; if (e.domain === "climate") return `Värmen ${place(e.area)} är ställd på ${nf(e.set)} grader`; if (e.domain === "cover") return `${n} är ${e.open ? "uppe" : "nere"}`;
      if (e.domain === "vacuum") return e.run === null ? "Dammsugaren står i dockan" : "Dammsugaren städar"; if (e.domain === "media_player") return `${n} är ${e.on ? "på" : "av"}`; if (e.dc === "enum") return `Diskmaskinen är ${e.v}`;
      return `${n} är ${nf(e.v)} ${e.unit}`.trim();
    }
  }
  return { Home, ROOMS, place, title };
})();
if (typeof module !== "undefined") module.exports = HEM;
