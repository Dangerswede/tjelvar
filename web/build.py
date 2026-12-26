"""python web/build.py modell.bin resultat.json ut-mapp"""
import json, os, shutil, sys
b, res, out = sys.argv[1:4]
R = json.load(open(res))
os.makedirs(out, exist_ok=True)
n = lambda v: f"{v:.0f}" if v == round(v) else f"{v:.1f}".replace(".", ",")
bars = "".join(f'<div><span>{k}</span><b><i style="width:{a:.0f}%"></i><u style="left:calc({h:.0f}% - {3 if h > 50 else 0}px)"></u></b><em>{a:.0f} %</em></div>' for k, a, h in R["sections"])
R_ = f'''<div class="two"><div><h2>{n(R["test"])} procent rätt i hem den aldrig sett</h2><p>{R["n"]} meningar i 34 hem som andra har hittat på låstes innan modellen tränades om. Siffran gäller svenska namn på rum och prylar. Rätt betyder rätt åtgärd på rätt enhet med rätt värde, i alla led av meningen.</p><p>Home Assistants inbyggda svenska tolk klarar {n(R["ha"])} procent av samma meningar.</p></div><div class="big">{n(R["test"])} %</div></div>
<div class="vs">{bars}</div><p class="dim">Röd stapel är Tjelvar, svart streck är Home Assistants inbyggda tolk. De tre understa hemmen är egna och har körts förut, så de siffrorna är för snälla. Meningarna är skrivna eller översatta av samma AI som byggde modellen, så ditt eget tal är det slutliga provet.</p>
<div class="nums"><div><strong>{n(R["params"])} miljoner</strong>parametrar, {n(R["mb"])} MB på disk</div><div><strong>{R["ms"]} ms</strong>per mening på två processorkärnor, utan grafikkort</div><div><strong>{n(R["ext"])} %</strong>på Home Assistants egna svenska testmeningar, {R["ext_n"]} stycken som modellen inte utvecklats mot</div><div><strong>{n(R["fa"])} %</strong>av {R["fa_n"]} vanliga svenska meningar hade fått något att hända av misstag</div></div>'''
h = open("web/index.src.html", encoding="utf8").read().replace("@@RESULT@@", R_).replace("@@BYTES@@", str(os.path.getsize(b)))
open(f"{out}/index.html", "w", encoding="utf8").write(h)
shutil.copy(b, f"{out}/modell.bin")
for f in ("tjelvar.js", "home.js"): shutil.copy(f"web/{f}", out)
print("ok", os.listdir(out))
