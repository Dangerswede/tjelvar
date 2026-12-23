"""Tre andra hem än det modellen byggdes kring. Skrivna innan 1.1 kördes på dem (84 %). Sedan 1.2 är de utvecklingstest.

python -m eval.andra_hem modell.npz [-v]
"""
import sys
from collections import Counter

from tjelvar.home import Entity, Home
from tjelvar.runtime import Result, Tjelvar

from .common import ops_key, parse_spec


def hem(rows, floors=None):
    ents, areas = [], {}
    for i, r in enumerate(rows):
        name, dom, area, dc = (*r, "", "")[:4]
        if area:
            areas[area] = ()
        ents.append(Entity(f"{dom}.x{i}", name, dom, area or None, dc, "on" if dom == "light" and i % 2 else "off"))
    return Home(ents, areas, floors or {})


LAGENHET = hem([("Taklampa vardagsrum", "light", "Vardagsrum"), ("Golvlampa", "light", "Vardagsrum"), ("Fönsterlampor", "light", "Vardagsrum"), ("Bokhylla", "light", "Vardagsrum"),
                ("Sänglampa vänster", "light", "Sovrum"), ("Sänglampa höger", "light", "Sovrum"), ("Taklampa sovrum", "light", "Sovrum"), ("Kökstak", "light", "Kök"), ("Diskbänksbelysning", "light", "Kök"),
                ("Hallampa", "light", "Hall"), ("Badrumslampa", "light", "Badrum"), ("Ljusslinga balkong", "switch", "Balkong"), ("Sonos Beam", "media_player", "Vardagsrum", "speaker"),
                ("Sonos kök", "media_player", "Kök", "speaker"), ("Kaffebryggare", "switch", "Kök", "outlet"), ("Rullgardin sovrum", "cover", "Sovrum", "blind"), ("Luftrenare", "fan", "Sovrum"),
                ("Ytterdörr", "lock", "Hall"), ("Balkongdörr", "binary_sensor", "Vardagsrum", "door"), ("Fönster sovrum", "binary_sensor", "Sovrum", "window"), ("Temperatur vardagsrum", "sensor", "Vardagsrum", "temperature"),
                ("Temperatur sovrum", "sensor", "Sovrum", "temperature"), ("Luftfuktighet badrum", "sensor", "Badrum", "humidity"), ("Rörelse hall", "binary_sensor", "Hall", "motion"), ("Att göra", "todo", ""), ("Inköpslista", "todo", "")])
LAGENHET_T = """
släck i vardagsrummet => off a=Vardagsrum d=light
tänd bokhyllan => on e=Bokhylla
kan du tända fönsterlamporna => on e=Fönsterlampor
släck taklampan i sovrummet => off e=Taklampa sovrum
tänd vänster sänglampa => on e=Sänglampa vänster
släck båda sänglamporna => off e=Sänglampa vänster+Sänglampa höger
sätt på kaffebryggaren => on e=Kaffebryggare
stäng av kaffet => off e=Kaffebryggare
dra ner rullgardinen => close e=Rullgardin sovrum
dra upp rullgardinen till hälften => setpos e=Rullgardin sovrum v=50
tänd slingan på balkongen => on e=Ljusslinga balkong
är ytterdörren låst => q e=Ytterdörr
lås ytterdörren => lock e=Ytterdörr
är balkongdörren stängd => q e=Balkongdörr
är fönstret i sovrummet öppet => q e=Fönster sovrum
hur varmt är det i vardagsrummet => measure a=Vardagsrum dc=temperature | q e=Temperatur vardagsrum
hur fuktigt är det i badrummet => measure a=Badrum dc=humidity | q e=Luftfuktighet badrum
dimra golvlampan till 20 procent => dim e=Golvlampa v=20
lite mindre ljus i vardagsrummet tack => dim_down a=Vardagsrum d=light
det är för ljust i sovrummet => dim_down a=Sovrum d=light
höj volymen i köket => vol_up a=Kök | vol_up e=Sonos kök
pausa musiken i vardagsrummet => pause a=Vardagsrum | pause e=Sonos Beam
starta luftrenaren => on e=Luftrenare
släck allt => off home d=light
släck allt utom i hallen => off home d=light x=Hall
godnatt => night
lägg till kaffefilter på inköpslistan => list_add e=Inköpslista i=kaffefilter
lägg till ring tandläkaren på att göra => list_add e=Att göra i=ring tandläkaren
tänd diskbänken och släck taket i köket => on e=Diskbänksbelysning ; off e=Kökstak
gör sovrummet varmvitt => temp a=Sovrum d=light k=warm
"""

ENGELSKA = hem([("Kitchen Ceiling Light", "light", "Kitchen"), ("Kitchen Counter", "light", "Kitchen"), ("Living Room Lamp", "light", "Living Room"), ("TV Backlight", "light", "Living Room"), ("Bedroom Lamp", "light", "Bedroom"),
                ("Hallway Light", "light", "Hallway"), ("Office Desk Lamp", "light", "Office"), ("Front Door", "lock", "Hallway"), ("Living Room Blinds", "cover", "Living Room", "blind"), ("Bedroom Temperature", "sensor", "Bedroom", "temperature"),
                ("Living Room Speaker", "media_player", "Living Room", "speaker"), ("Coffee Maker", "switch", "Kitchen", "outlet"), ("Bathroom Fan", "fan", "Bathroom"), ("Bathroom Light", "light", "Bathroom"),
                ("Garage Door", "cover", "Garage", "garage_door"), ("Shopping List", "todo", "")])
ENGELSKA_T = """
släck i köket => off a=Kitchen d=light
tänd i vardagsrummet => on a=Living Room d=light
tänd lampan i sovrummet => on a=Bedroom d=light | on e=Bedroom Lamp
släck i hallen => off a=Hallway d=light | off e=Hallway Light
tänd skrivbordslampan => on e=Office Desk Lamp
tänd på kontoret => on a=Office d=light | on e=Office Desk Lamp
är ytterdörren låst => q e=Front Door
hur varmt är det i sovrummet => measure a=Bedroom dc=temperature | q e=Bedroom Temperature
sätt på kaffebryggaren => on e=Coffee Maker
dra ner persiennerna i vardagsrummet => close a=Living Room d=cover | close e=Living Room Blinds
starta fläkten i badrummet => on a=Bathroom d=fan | on e=Bathroom Fan
öppna garageporten => open e=Garage Door
släck badrummet => off a=Bathroom d=light | off e=Bathroom Light
tänd kitchen counter => on e=Kitchen Counter
lägg till mjölk på inköpslistan => list_add e=Shopping List i=mjölk | list_add i=mjölk
"""

LANDET = hem([("Köket tak", "light", "Kök"), ("Köksfönster", "light", "Kök"), ("Matbordet", "light", "Matrum"), ("Uterummet", "light", "Uterum"), ("Vardagsrum spottar", "light", "Vardagsrum"), ("Vitrinskåp", "light", "Vardagsrum"),
              ("Elsas lampa", "light", "Elsas rum"), ("Hugos lampa", "light", "Hugos rum"), ("Tvättstugan", "light", "Tvättstuga"), ("Fasadbelysning", "light", "Utomhus"), ("Lyktstolpen", "light", "Utomhus"), ("Garagebelysning", "light", "Garage"),
              ("Garageport", "cover", "Garage", "garage_door"), ("Markis altan", "cover", "Altan", "awning"), ("Termostat vardagsrum", "climate", "Vardagsrum"), ("Termostat kök", "climate", "Kök"), ("Element Elsa", "climate", "Elsas rum"),
              ("Element Hugo", "climate", "Hugos rum"), ("Bergvärme framledning", "sensor", "Pannrum", "temperature"), ("Automower", "lawn_mower", "Utomhus"), ("Dammsugare övervåning", "vacuum", "Övre hall"), ("Dammsugare nedervåning", "vacuum", "Hall"),
              ("Tesla Batteri", "sensor", "Garage", "battery"), ("Tesla Laddkabel", "binary_sensor", "Garage", "plug"), ("Tesla Räckvidd", "sensor", "Garage", "distance"), ("Tesla Lås", "lock", "Garage"), ("Easee Laddare effekt", "sensor", "Garage", "power"),
              ("Entrédörr", "lock", "Hall"), ("Altandörr", "binary_sensor", "Vardagsrum", "door"), ("Källarfönster", "binary_sensor", "Källare", "window"), ("Vattenläcka tvättstuga", "binary_sensor", "Tvättstuga", "moisture"),
              ("Brandvarnare hall", "binary_sensor", "Hall", "smoke"), ("Tv vardagsrum", "media_player", "Vardagsrum", "tv"), ("Högtalare kök", "media_player", "Kök", "speaker"), ("Bastu", "switch", "Källare"), ("Poolpump", "switch", "Utomhus"),
              ("Utetemperatur", "sensor", "Utomhus", "temperature"), ("Elförbrukning", "sensor", "", "power"), ("Handla", "todo", "")],
             {"Övervåning": ((), ("Elsas rum", "Hugos rum", "Övre hall")), "Bottenvåning": ((), ("Kök", "Matrum", "Vardagsrum", "Hall", "Tvättstuga")), "Källarplan": ((), ("Källare", "Pannrum"))})
LANDET_T = """
släck på övervåningen => off f=Övervåning d=light
släck hos elsa => off a=Elsas rum d=light | off e=Elsas lampa
tänd i hugos rum => on a=Hugos rum d=light | on e=Hugos lampa
tänd fasadbelysningen => on e=Fasadbelysning
släck utebelysningen => off a=Utomhus d=light | off e=Fasadbelysning
tänd ute => on a=Utomhus d=light
stäng garageporten => close e=Garageport
är garaget stängt => q e=Garageport | all a=Garage dc=garage st=closed
fäll ut markisen => open e=Markis altan
veva in markisen => close e=Markis altan
sätt värmen i elsas rum på 19 grader => climate_set a=Elsas rum v=19 | climate_set e=Element Elsa v=19
höj värmen i vardagsrummet => climate_up a=Vardagsrum | climate_up e=Termostat vardagsrum
det är kallt i köket => climate_up a=Kök | climate_up e=Termostat kök
hur mycket batteri har teslan => q e=Tesla Batteri
är teslan låst => q e=Tesla Lås
hur långt kommer teslan => q e=Tesla Räckvidd
är laddkabeln i => q e=Tesla Laddkabel
är altandörren stängd => q e=Altandörr
är källarfönstret öppet => q e=Källarfönster
är det någon vattenläcka => which home dc=moisture st=on | q e=Vattenläcka tvättstuga | all home dc=moisture st=off
sätt på bastun => on e=Bastu
stäng av poolpumpen => off e=Poolpump
starta gräsklipparen => vac_start e=Automower
kör dammsugaren på övervåningen => vac_start e=Dammsugare övervåning | vac_start f=Övervåning
stäng av tvn => off e=Tv vardagsrum
tänd spottarna i vardagsrummet => on e=Vardagsrum spottar
släck matbordet => off e=Matbordet
hur kallt är det ute => measure a=Utomhus dc=temperature | q e=Utetemperatur | weather asp=temp
hur mycket el drar vi just nu => q e=Elförbrukning | measure home dc=power
skriv upp jäst på handla => list_add e=Handla i=jäst
"""


def kör(alla):
    v, ha = "-v" in sys.argv, sys.argv[1] == "ha"         # "ha" = Home Assistants inbyggda tolk, som jämförelse
    m = None if ha else Tjelvar(sys.argv[1])
    tot = Counter()
    for namn, h, txt, rum in alla:
        if ha:
            from .baseline import HA
            tolk = HA(h)
        else:
            m.set_home(h)
        rows = [l.split(" => ") for l in txt.strip().splitlines()]
        ok = 0
        for t, g in rows:
            r = Result(t, tolk.parse(t, rum), 1.0, 1.0) if ha else m.parse(t, rum)
            rätt = {tuple(ops_key(h, f, rum)) for f in parse_spec(g, h)}
            bra = tuple(ops_key(h, r.frames, rum)) in rätt
            ok += bra
            if v and not bra:
                print(f"   ✗ {t}\n       facit  {g}\n       modell {[(f.intent, [h.cands[i].refs[0] if h.cands[i].kind != 'entity' else h.by_id[h.cands[i].refs[0]].name for i in f.targets], {k: x for k, x in f.slots.items()}) for f in r.frames]} p={r.pmin:.2f}")
        tot["ok"] += ok
        tot["n"] += len(rows)
        print(f"{namn}: {ok}/{len(rows)}")
    print(f"TOTALT {tot['ok']}/{tot['n']} = {100 * tot['ok'] / tot['n']:.1f} %")


HEM = (("Lägenhet i stan", LAGENHET, LAGENHET_T, "Vardagsrum"), ("Hem med engelska namn", ENGELSKA, ENGELSKA_T, "Living Room"), ("Hus på landet", LANDET, LANDET_T, "Kök"))

if __name__ == "__main__":
    kör(HEM)
