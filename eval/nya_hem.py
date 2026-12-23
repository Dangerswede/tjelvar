"""Fryst test för 1.2: tre hem till, skrivna innan träningsdatan ändrades. Körs när allt annat är klart.

python -m eval.nya_hem modell.npz [-v]
"""
from .andra_hem import hem, kör

RADHUS = hem([("Kök tak", "light", "Kök"), ("Köksbord", "light", "Kök"), ("Spotlights kök", "light", "Kök"), ("Tv-hörnan", "light", "Vardagsrum"), ("Soffhörnan", "light", "Vardagsrum"), ("Piano", "light", "Vardagsrum"),
              ("Sänglampa Per", "light", "Stora sovrummet"), ("Sänglampa Eva", "light", "Stora sovrummet"), ("Nattlampa Alva", "light", "Alvas rum"), ("Taklampa Alva", "light", "Alvas rum"), ("Skrivbordet", "light", "Arbetsrum"),
              ("Trapphuset", "light", "Trapp"), ("Entrébelysning", "light", "Entré"), ("Baksidan", "light", "Uteplats"), ("Krukväxter", "switch", "Vardagsrum"), ("Motorvärmare", "switch", "Carport"), ("Element arbetsrum", "climate", "Arbetsrum"),
              ("Luftvärmepump", "climate", "Vardagsrum"), ("Golvvärme badrum", "climate", "Badrum"), ("Markis baksidan", "cover", "Uteplats", "awning"), ("Persienn arbetsrum", "cover", "Arbetsrum", "blind"), ("Persienn kök", "cover", "Kök", "blind"),
              ("Ytterdörr", "lock", "Entré"), ("Altandörr", "lock", "Uteplats"), ("Köksfönster", "binary_sensor", "Kök", "window"), ("Sovrumsfönster", "binary_sensor", "Stora sovrummet", "window"), ("Roomba", "vacuum", "Entré"),
              ("Husqvarna 305", "lawn_mower", "Uteplats"), ("Volvo Batterinivå", "sensor", "Carport", "battery"), ("Volvo Räckvidd", "sensor", "Carport", "distance"), ("Volvo Lås", "lock", "Carport"), ("Temperatur Alva", "sensor", "Alvas rum", "temperature"),
              ("Temperatur ute", "sensor", "Uteplats", "temperature"), ("Tvättmaskin status", "sensor", "Badrum", "enum"), ("TV", "media_player", "Vardagsrum", "tv"), ("Kök Sonos", "media_player", "Kök", "speaker"), ("ICA-listan", "todo", "")],
             {"Övervåning": ((), ("Stora sovrummet", "Alvas rum", "Arbetsrum")), "Entréplan": ((), ("Kök", "Vardagsrum", "Entré", "Badrum"))})
RADHUS_T = """
tänd över köksbordet => on e=Köksbord
släck spotlightsen i köket => off e=Spotlights kök
tänd i tv-hörnan => on e=Tv-hörnan
släck vid pianot => off e=Piano
tänd båda sänglamporna => on e=Sänglampa Per+Sänglampa Eva
släck evas sänglampa => off e=Sänglampa Eva
dimra nattlampan hos alva till tio procent => dim e=Nattlampa Alva v=10
släck hos alva => off a=Alvas rum d=light
hur varmt är det hos alva => measure a=Alvas rum dc=temperature | q e=Temperatur Alva
tänd i trappen => on a=Trapp d=light | on e=Trapphuset
släck på baksidan => off e=Baksidan | off a=Uteplats d=light
släck hela övervåningen => off f=Övervåning d=light
fäll ut markisen => open e=Markis baksidan
kan du dra in markisen => close e=Markis baksidan
fäll ut markisen till hälften => setpos e=Markis baksidan v=50
dra upp persiennen i köket => open e=Persienn kök
stäng persiennen på arbetsrummet => close e=Persienn arbetsrum
sätt elementet i arbetsrummet på 20 grader => climate_set e=Element arbetsrum v=20
sänk golvvärmen => climate_down e=Golvvärme badrum
det är för varmt i vardagsrummet => climate_down a=Vardagsrum | climate_down e=Luftvärmepump
klipp gräset => vac_start e=Husqvarna 305
skicka hem gräsklipparen => vac_dock e=Husqvarna 305
starta dammsugaren => vac_start e=Roomba
är volvon låst => q e=Volvo Lås
lås volvon => lock e=Volvo Lås
hur mycket räckvidd har volvon => q e=Volvo Räckvidd
är altandörren låst => q e=Altandörr
är något fönster öppet => which home dc=window st=open | all home dc=window st=closed
sätt på motorvärmaren => on e=Motorvärmare
är tvättmaskinen klar => q e=Tvättmaskin status
ta bort bananer från ica listan => list_remove e=ICA-listan i=bananer
lägg till blöjor och våtservetter => list_add i=blöjor ; list_add i=våtservetter | list_add e=ICA-listan i=blöjor ; list_add e=ICA-listan i=våtservetter
"""

STUGA = hem([("Storstugan tak", "light", "Storstuga"), ("Öppna spisen", "light", "Storstuga"), ("Kökslampan", "light", "Kök"), ("Loftet", "light", "Loft"), ("Sänglampa 1", "light", "Loft"), ("Sänglampa 2", "light", "Loft"), ("Verandan", "light", "Veranda"),
             ("Dasset", "light", "Dass"), ("Gäststugan", "light", "Gäststuga"), ("Boden", "light", "Bod"), ("Bryggan", "light", "Brygga"), ("Flaggstång", "switch", "Tomt"), ("Vattenpump", "switch", "Bod"), ("Varmvatten", "switch", "Kök"),
             ("Element storstuga", "climate", "Storstuga"), ("Element gäststuga", "climate", "Gäststuga"), ("Frostvakt", "climate", "Badrum"), ("Temperatur inne", "sensor", "Storstuga", "temperature"), ("Temperatur gäststuga", "sensor", "Gäststuga", "temperature"),
             ("Badtemperatur", "sensor", "Brygga", "temperature"), ("Utetemperatur", "sensor", "Tomt", "temperature"), ("Dörr storstuga", "binary_sensor", "Storstuga", "door"), ("Dörr gäststuga", "binary_sensor", "Gäststuga", "door"),
             ("Fukt under diskbänken", "binary_sensor", "Kök", "moisture"), ("Rörelse veranda", "binary_sensor", "Veranda", "motion"), ("Ytterdörrslås", "lock", "Storstuga"), ("Klipparen", "lawn_mower", "Tomt"), ("Kökshögtalaren", "media_player", "Kök", "speaker"),
             ("Elmätare effekt", "sensor", "", "power"), ("Att fixa", "todo", ""), ("Handla", "todo", "")])
STUGA_T = """
tänd i storstugan => on a=Storstuga d=light
släck vid öppna spisen => off e=Öppna spisen
tänd på loftet => on a=Loft d=light | on e=Loftet
släck båda sänglamporna på loftet => off e=Sänglampa 1+Sänglampa 2
släck sänglampa två => off e=Sänglampa 2
tänd på verandan => on a=Veranda d=light | on e=Verandan
tänd på dasset => on a=Dass d=light | on e=Dasset
släck i gäststugan => off a=Gäststuga d=light | off e=Gäststugan
tänd bryggan => on a=Brygga d=light | on e=Bryggan
sätt på vattenpumpen => on e=Vattenpump
stäng av varmvattnet => off e=Varmvatten
höj värmen i gäststugan till 18 grader => climate_set a=Gäststuga v=18 | climate_set e=Element gäststuga v=18
det är kallt i storstugan => climate_up a=Storstuga | climate_up e=Element storstuga
hur varmt är det inne => q e=Temperatur inne | measure a=Storstuga dc=temperature
hur varmt är det i gäststugan => measure a=Gäststuga dc=temperature | q e=Temperatur gäststuga
hur varmt är det i vattnet => q e=Badtemperatur | measure a=Brygga dc=temperature
är dörren till gäststugan stängd => q e=Dörr gäststuga
läcker det under diskbänken => q e=Fukt under diskbänken
rör sig någon på verandan => q e=Rörelse veranda | which a=Veranda dc=motion st=on
lås stugan => lock e=Ytterdörrslås | lock home
är det låst => q e=Ytterdörrslås | all home d=lock st=locked
starta klipparen => vac_start e=Klipparen
parkera gräsklipparen => vac_dock e=Klipparen
släck allt utom på verandan => off home d=light x=Veranda | off home d=light x=Verandan
släck överallt => off home d=light
spela radio i köket => play_media a=Kök q=radio | play_media e=Kökshögtalaren q=radio
hur mycket ström använder vi => q e=Elmätare effekt | measure home dc=power
skriv upp laga hängrännan på att fixa listan => list_add e=Att fixa i=laga hängrännan
"""

ENGELSK_VILLA = hem([("Kitchen Island", "light", "Kitchen"), ("Kitchen Spots", "light", "Kitchen"), ("Dining Table", "light", "Dining Room"), ("Living Room Ceiling", "light", "Living Room"), ("Floor Lamp", "light", "Living Room"), ("Window Lights", "light", "Living Room"),
                     ("Bedside Lamp Left", "light", "Master Bedroom"), ("Bedside Lamp Right", "light", "Master Bedroom"), ("Kids Room Night Light", "light", "Kids Room"), ("Laundry Light", "light", "Laundry Room"), ("Porch Light", "light", "Outside"),
                     ("Garden Lights", "light", "Garden"), ("Basement Light", "light", "Basement"), ("Hallway Motion", "binary_sensor", "Hallway", "motion"), ("Back Door", "binary_sensor", "Kitchen", "door"), ("Front Door Lock", "lock", "Hallway"),
                     ("Bedroom Window", "binary_sensor", "Master Bedroom", "window"), ("Living Room Temperature", "sensor", "Living Room", "temperature"), ("Outdoor Temperature", "sensor", "Outside", "temperature"), ("Bathroom Humidity", "sensor", "Bathroom", "humidity"),
                     ("Thermostat", "climate", "Living Room"), ("Robot Vacuum", "vacuum", "Hallway"), ("Lawn Mower", "lawn_mower", "Garden"), ("Washing Machine", "switch", "Laundry Room"), ("Heater", "switch", "Garage"), ("Bedroom Curtains", "cover", "Master Bedroom", "curtain"),
                     ("Garage Door", "cover", "Garage", "garage"), ("Patio Awning", "cover", "Patio", "awning"), ("Kitchen Speaker", "media_player", "Kitchen", "speaker"), ("Living Room TV", "media_player", "Living Room", "tv"), ("Groceries", "todo", "")])
ENGELSK_VILLA_T = """
tänd i köket => on a=Kitchen d=light
tänd köksön => on e=Kitchen Island
släck matbordet => off e=Dining Table
släck golvlampan => off e=Floor Lamp
tänd fönsterlamporna => on e=Window Lights
släck i matsalen => off a=Dining Room d=light | off e=Dining Table
släck vänster sänglampa => off e=Bedside Lamp Left
släck båda sänglamporna => off e=Bedside Lamp Left+Bedside Lamp Right
tänd nattlampan i barnrummet => on e=Kids Room Night Light
släck i tvättstugan => off a=Laundry Room d=light | off e=Laundry Light
tänd i trädgården => on a=Garden d=light | on e=Garden Lights
tänd i källaren => on a=Basement d=light | on e=Basement Light
är bakdörren stängd => q e=Back Door
är ytterdörren låst => q e=Front Door Lock
lås upp ytterdörren => unlock e=Front Door Lock
är sovrumsfönstret öppet => q e=Bedroom Window
hur varmt är det i vardagsrummet => measure a=Living Room dc=temperature | q e=Living Room Temperature
hur kallt är det ute => measure a=Outside dc=temperature | q e=Outdoor Temperature | weather asp=temp
höj värmen => climate_up e=Thermostat | climate_up
starta dammsugaren => vac_start e=Robot Vacuum
kör igång gräsklipparen => vac_start e=Lawn Mower
stäng av tvättmaskinen => off e=Washing Machine
dra för gardinerna i sovrummet => close e=Bedroom Curtains | close a=Master Bedroom dc=curtain
stäng garaget => close e=Garage Door
veva ut markisen => open e=Patio Awning
sänk volymen i köket => vol_down a=Kitchen | vol_down e=Kitchen Speaker
stäng av tvn => off e=Living Room TV
lägg till ost => list_add i=ost | list_add e=Groceries i=ost
"""

HEM = (("Radhus", RADHUS, RADHUS_T, "Vardagsrum"), ("Sommarstuga", STUGA, STUGA_T, "Storstuga"), ("Villa med engelska namn", ENGELSK_VILLA, ENGELSK_VILLA_T, "Living Room"))

if __name__ == "__main__":
    kör(HEM)
