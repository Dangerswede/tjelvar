"""Modellens utdataspråk: fasta symboler plus pekare. Grammatiken gör ogiltiga svar omöjliga."""
from __future__ import annotations

from dataclasses import dataclass, field

INTENTS = """on off toggle dim dim_up dim_down color temp open close stop setpos lock unlock
climate_set climate_up climate_down fan_speed
play pause next prev vol_set vol_up vol_down mute unmute play_media
vac_start vac_dock vac_area
list_add list_done list_remove list_show
timer_start timer_cancel timer_cancel_all timer_inc timer_dec timer_pause timer_resume timer_status
broadcast q which all count measure weather time date
up down repeat yes no nevermind greet thanks who help how joke night morning unknown""".split()
DOMAINS = "light switch fan media_player cover climate lock vacuum person all".split()
DCLASSES = """window door garage gate blind curtain shutter awning opening motion smoke moisture battery
temperature humidity power energy illuminance co2 speaker tv outlet""".split()
STATES = "on off open closed locked unlocked home away".split()
COLORS = "white red green blue yellow orange purple pink turquoise brown".split()
KELVIN = "warm neutral cool".split()
DAYS = "today tomorrow weekend tonight".split()
ASPECTS = "temp rain wind snow sun".split()
CONSTS = [0, 1, 2, 5, 10, 15, 20, 25, 30, 33, 40, 45, 50, 60, 66, 70, 75, 80, 90, 100]
NUM_KEYS = "v h m s sh sm ss".split()             # följs av ett tal
SPAN_KEYS = "n i q msg cmd miss".split()          # följs av första och sista ordet i yttrandet

FIXED = (["<pad>", "<bos>", "<eos>", "<sep>", "same", "home", "x", "k", "half"] + INTENTS
         + [f"d:{d}" for d in DOMAINS] + [f"dc:{d}" for d in DCLASSES] + [f"st:{d}" for d in STATES]
         + [f"c:{d}" for d in COLORS] + [f"k:{d}" for d in KELVIN] + [f"day:{d}" for d in DAYS]
         + [f"asp:{d}" for d in ASPECTS] + [f"#{c}" for c in CONSTS] + [f"<{k}>" for k in NUM_KEYS + SPAN_KEYS]
         + ["d:valve"])                                   # nytt läggs sist: då går det att träna vidare från äldre vikter
FID = {t: i for i, t in enumerate(FIXED)}
V = len(FIXED)
PAD, BOS, EOS, SEP = 0, 1, 2, 3
_INTENT_IDS = {FID[i] for i in INTENTS}
_CONST_IDS = {FID[f"#{c}"] for c in CONSTS}
_NUM_IDS = {FID[f"<{k}>"] for k in NUM_KEYS} | {FID["k"]}
_SPAN_IDS = {FID[f"<{k}>"] for k in SPAN_KEYS}
_SLOT_IDS = [i for i, t in enumerate(FIXED) if i > SEP and i not in _INTENT_IDS and i not in _CONST_IDS and t != "half"]


@dataclass
class Frame:
    intent: str
    targets: list[int] = field(default_factory=list)   # kandidatindex (enheter, rum, våningar)
    excl: list[int] = field(default_factory=list)
    same: bool = False
    home: bool = False
    slots: dict = field(default_factory=dict)          # d dc st c k day asp v h m s ... n i q msg cmd miss
    p: float = 1.0


class Grammar:
    """Tillåtna nästa symboler. Tillståndet beror bara på föregående symbol(er)."""

    def __init__(self, n_cand: int, n_words: int, num_words: list[int]):
        self.C, self.U, self.nums = n_cand, n_words, num_words
        self.state, self.first, self.seen = "intent", 0, set()

    def allowed(self) -> list[int]:
        c0, w0 = V, V + self.C
        if self.state == "intent":
            return sorted(_INTENT_IDS)
        if self.state == "num":
            return sorted(_CONST_IDS) + [w0 + i for i in self.nums]
        if self.state == "span1":
            return [w0 + i for i in range(self.U)]
        if self.state == "span2":
            return [w0 + i for i in range(self.first, self.U)]
        out = [EOS, SEP] + [s for s in _SLOT_IDS if s not in self.seen] + list(range(c0, c0 + self.C))
        if self.state == "afternum":
            out.append(FID["half"])
        return out

    def push(self, t: int) -> None:
        w0 = V + self.C
        if self.state == "intent":
            self.state, self.seen = "slot", set()
        elif self.state == "num":
            self.state = "afternum"
        elif self.state == "span1":
            self.first, self.state = t - w0, "span2"
        elif self.state == "span2":
            self.state = "slot"
        elif t == SEP:
            self.state = "intent"
        elif t in _NUM_IDS:
            self.state = "num"
            self.seen.add(t)
        elif t in _SPAN_IDS:
            self.state = "span1"
            self.seen.add(t)
        else:
            if t < V:
                self.seen.add(t)
            self.state = "slot"


def decode(ids: list[int], n_cand: int, toks, src: str) -> list[Frame]:
    """Symbolföljd -> ramar. `toks` är text.Tok-listan så att fritext kopieras ordagrant ur originalet."""
    w0, frames, cur, i, tgt = V + n_cand, [], None, 0, "targets"

    def number(j):
        t = ids[j]
        return (float(FIXED[t][1:]) if t < V else toks[t - w0].num)

    while i < len(ids):
        t = ids[i]
        if t == EOS:
            break
        if t == SEP:
            cur = None
        elif cur is None:
            cur, tgt = Frame(FIXED[t]), "targets"
            frames.append(cur)
        elif V <= t < w0:
            getattr(cur, tgt).append(t - V)
        else:
            name = FIXED[t]
            if name in ("same", "home"):
                setattr(cur, name, True)
            elif name == "x":
                tgt = "excl"
            elif t in _NUM_IDS:
                v = number(i + 1) if i + 1 < len(ids) else None
                i += 1
                if i + 1 < len(ids) and ids[i + 1] == FID["half"]:
                    v, i = (v or 0) + 0.5, i + 1
                cur.slots[name.strip("<>")] = v
            elif t in _SPAN_IDS:
                if i + 2 < len(ids):
                    a, b = ids[i + 1] - w0, ids[i + 2] - w0
                    cur.slots[name.strip("<>")] = src[toks[a].start:toks[b].end]
                i += 2
            elif ":" in name:
                k, v = name.split(":", 1)
                cur.slots[k] = v
        i += 1
    return frames
