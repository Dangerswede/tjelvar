"""Engelska namn på rum och prylar. Många svenska hem har dem, men man pratar svenska med huset."""
from tjelvar.morph import area_definite, compound, definite, genitive

_t = lambda s: {a.strip(): [x.strip() for x in b.split("|")] for a, b in (r.split("=") for r in s.replace("\n", ";").split(";") if "=" in r)}
AREA = _t("""Kök=Kitchen;Vardagsrum=Living Room|Livingroom|Lounge;Sovrum=Bedroom|Master Bedroom;Badrum=Bathroom;Hall=Hallway|Hall;Kontor=Office
Källare=Basement|Cellar;Garage=Garage;Vind=Attic;Tvättstuga=Laundry Room|Laundry;Entré=Entrance|Front Hall|Entry;Toalett=Toilet|WC;Gästrum=Guest Room|Guestroom
Barnrum=Kids Room|Nursery|Children's Room;Lekrum=Playroom|Play Room;Matsal=Dining Room;Matrum=Dining Area;Altan=Deck;Balkong=Balcony;Uteplats=Patio
Trädgård=Garden|Yard;Bastu=Sauna;Förråd=Storage|Storage Room|Shed;Klädkammare=Closet|Walk-in Closet;Arbetsrum=Study|Office;Bibliotek=Library
Allrum=Family Room|Common Room;Uterum=Sunroom|Conservatory;Växthus=Greenhouse;Verkstad=Workshop;Pannrum=Boiler Room|Furnace Room;Teknikrum=Utility Room|Tech Room
Terrass=Terrace;Loft=Loft;Carport=Carport;Gäststuga=Guest House|Cabin;Veranda=Porch|Veranda;Pool=Pool;Gym=Gym|Home Gym;Hobbyrum=Hobby Room;Mediarum=Media Room|Cinema
Musikrum=Music Room;Hemmakontor=Home Office;Tvättrum=Washroom;Duschrum=Shower Room|Shower;Gästtoalett=Guest Toilet|Guest Bathroom;Serverrum=Server Room;Korridor=Corridor
Trapphus=Stairs|Stairwell|Stairway;Spelrum=Game Room;Stall=Stable;Lada=Barn;Skafferi=Pantry;Brygga=Dock|Jetty;Vinkällare=Wine Cellar;Stuga=Cottage
Stora sovrummet=Master Bedroom|Main Bedroom;Lilla sovrummet=Small Bedroom;Övre hallen=Upstairs Hallway|Upper Hall;Nedre hallen=Downstairs Hallway
Övre badrummet=Upstairs Bathroom;Nedre badrummet=Downstairs Bathroom;Barnens rum=Kids Room;Utomhus=Outside|Outdoors|Outdoor;Ute=Outside|Outdoor;Baksidan=Backyard|Back Yard
Framsidan=Front Yard|Frontyard;Sovrum 1=Bedroom 1;Sovrum 2=Bedroom 2;Sovrum 3=Bedroom 3;Sovrum 4=Bedroom 4""")
FLOOR = _t("""Övervåning=Upstairs|Second Floor|Upper Floor|Top Floor|Upper;Bottenvåning=Ground Floor|Downstairs|Main Floor|Ground|Main;Nedervåning=Downstairs|Ground Floor|Lower
Källarplan=Basement Floor;Vindsvåning=Attic Floor;Entréplan=Entrance Floor|Ground Floor;Plan 1=Floor 1;Plan 2=Floor 2;Undervåning=Lower Floor;Källarvåning=Basement Level
Andra våningen=Second Floor|Second|2nd Floor;Första våningen=First Floor|First|1st Floor""")
THING = _t("""lampa=Lamp|Light;taklampa=Ceiling Light|Ceiling Lamp|Ceiling;golvlampa=Floor Lamp;bordslampa=Table Lamp;skrivbordslampa=Desk Lamp|Desk Light;sänglampa=Bedside Lamp|Bed Lamp|Bedside Light
nattlampa=Night Light|Night Lamp|Nightlight;läslampa=Reading Lamp|Reading Light;fönsterlampa=Window Lamp|Window Light;vägglampa=Wall Lamp|Wall Light;hörnlampa=Corner Lamp;spotlight=Spotlight|Spot
ledlist=LED Strip|Light Strip;ljusslinga=String Lights|Fairy Lights;ljuskrona=Chandelier;bänkbelysning=Counter Light|Counter Lights|Counter;takbelysning=Ceiling Lights;garderobslampa=Wardrobe Light|Closet Light
pendel=Pendant|Pendant Light;utelampa=Outdoor Light|Outdoor Lamp;fasadbelysning=Facade Lights|Facade Light;trädgårdsbelysning=Garden Lights|Garden Light;adventsstjärna=Christmas Star|Advent Star
hyllbelysning=Shelf Light|Shelf Lights;spegelbelysning=Mirror Light;altanlampa=Deck Light|Patio Light;bänklampa=Bench Light|Counter Lamp;spishällslampa=Stove Light;trapplampa=Stair Light|Stairs Light
entrélampa=Entrance Light|Porch Light;matbordslampa=Dining Table Lamp|Dining Light;pianolampa=Piano Lamp;tvlampa=TV Light|TV Backlight;kristallkrona=Crystal Chandelier;lykta=Lantern;lavalampa=Lava Lamp
takspot=Ceiling Spot|Ceiling Spots;vitrinbelysning=Cabinet Light|Cabinet Lights;kökslampa=Kitchen Lamp|Kitchen Light;hallampa=Hall Light|Hallway Light;sidolampa=Side Lamp;effektbelysning=Accent Light|Accent Lights
mysbelysning=Mood Light|Mood Lights;julbelysning=Christmas Lights;skrivbordsbelysning=Desk Lights;trappbelysning=Stair Lights;krukväxtlampa=Plant Light|Grow Light;odlingslampa=Grow Light|Grow Lamp;arbetslampa=Work Light|Work Lamp
skrivbord=Desk;bokhylla=Bookshelf|Bookcase;soffa=Sofa|Couch;säng=Bed;matbord=Dining Table;spegel=Mirror;tavla=Painting|Picture;fönster=Window|Windows;trappa=Stairs|Staircase;byrå=Dresser;garderob=Wardrobe|Closet
bänk=Counter|Bench;hylla=Shelf;piano=Piano;fåtölj=Armchair;vitrinskåp=Cabinet;akvarium=Aquarium;soffbord=Coffee Table;diskbänk=Sink|Kitchen Sink;spis=Stove;köksö=Kitchen Island|Island;nattduksbord=Nightstand|Bedside Table
hörn=Corner;vägg=Wall;tak=Ceiling;ytterdörr=Front Door;dörr=Door;skåp=Cabinet;badkar=Bathtub;dusch=Shower;öppenspis=Fireplace;kamin=Fireplace|Stove;krukväxt=Plant;staket=Fence;uppfart=Driveway;brevlåda=Mailbox
kaffebryggare=Coffee Maker|Coffee Machine;motorvärmare=Engine Heater|Block Heater;julgran=Christmas Tree;vattenkokare=Kettle;element=Radiator|Heater;luftfuktare=Humidifier;avfuktare=Dehumidifier;cirkulationspump=Circulation Pump
poolpump=Pool Pump;fontän=Fountain;router=Router;server=Server;skrivare=Printer;dammsugare=Vacuum|Vacuum Cleaner|Robot Vacuum;stereo=Stereo;förstärkare=Amplifier;subwoofer=Subwoofer;projektor=Projector;brödrost=Toaster
mikrovågsugn=Microwave;ugn=Oven;torktumlare=Dryer|Tumble Dryer;handdukstork=Towel Rail|Towel Warmer|Towel Heater;värmekabel=Heating Cable;elfilt=Electric Blanket;luftrenare=Air Purifier|Air Cleaner;akvariepump=Aquarium Pump
bevattning=Irrigation|Watering;vattenspridare=Sprinkler;laddstation=Charging Station;billaddare=Car Charger|EV Charger;vattenpump=Water Pump;eluttag=Outlet|Socket;vägguttag=Wall Outlet|Wall Plug;terrassvärmare=Patio Heater;infravärme=Infrared Heater
robotgräsklippare=Robot Mower|Robotic Lawn Mower|Lawn Mower;gräsklippare=Lawn Mower|Mower;larm=Alarm;siren=Siren;nattläge=Night Mode;gästläge=Guest Mode;semesterläge=Vacation Mode|Holiday Mode;barnlås=Child Lock;kaffemaskin=Coffee Machine|Coffee Maker
espressomaskin=Espresso Machine;strykjärn=Iron;värmefläkt=Fan Heater|Heater Fan;datorskärm=Monitor;dator=Computer|PC;spelkonsol=Game Console;laddare=Charger;vinkyl=Wine Cooler|Wine Fridge;kylskåp=Fridge|Refrigerator;frys=Freezer
jacuzzi=Jacuzzi;badtunna=Hot Tub;bubbelpool=Hot Tub;diskmaskin=Dishwasher;tvättmaskin=Washing Machine|Washer;spishäll=Hob|Cooktop;torkskåp=Drying Cabinet;kombimaskin=Washer Dryer
fläkt=Fan;takfläkt=Ceiling Fan;golvfläkt=Floor Fan;bordsfläkt=Desk Fan|Table Fan;köksfläkt=Kitchen Fan|Range Hood|Cooker Hood;badrumsfläkt=Bathroom Fan;frånluftsfläkt=Exhaust Fan;ventilation=Ventilation
persienn=Blinds|Blind;rullgardin=Roller Blind|Shade|Shades;gardin=Curtain|Curtains;markis=Awning;jalusi=Shutter|Shutters;garageport=Garage Door;grind=Gate;takfönster=Skylight|Roof Window;port=Gate|Garage Door
altandörr=Patio Door|Terrace Door;förrådsdörr=Shed Door|Storage Door;källardörr=Basement Door;balkongdörr=Balcony Door;garagedörr=Garage Door;entrédörr=Front Door|Entrance Door;bakdörr=Back Door;sidodörr=Side Door
termostat=Thermostat;värmepump=Heat Pump;golvvärme=Floor Heating|Underfloor Heating;luftvärmepump=Heat Pump|Air Heat Pump;radiator=Radiator;luftkonditionering=Air Conditioner|Air Conditioning|AC
högtalare=Speaker|Speakers;radio=Radio;termometer=Thermometer;temperatur=Temperature;luftfuktighet=Humidity;fuktsensor=Humidity Sensor;koldioxid=CO2;rörelse=Motion;rörelsesensor=Motion Sensor|Motion;närvaro=Presence|Occupancy
öppning=Opening;fönstersensor=Window Sensor;dörrsensor=Door Sensor;batteri=Battery;lås=Lock;dörrlås=Door Lock;smartlås=Smart Lock;apparaten=;vänster=Left;höger=Right;mitten=Middle;fram=Front;bak=Back|Rear;övre=Upper|Top;nedre=Lower|Bottom;brytare=Switch;uttag=Outlet|Plug;plugg=Plug
robotdammsugare=Robot Vacuum|Vacuum Robot;mopprobot=Mop Robot;laddning=Charging;räckvidd=Range;laddningsnivå=Charge Level|Battery Level;batterinivå=Battery Level;laddkabel=Charging Cable;fönstren=Windows;dörrar=Doors;motorhuv=Hood
bagagelucka=Trunk;baklucka=Tailgate;körsträcka=Odometer;laddningseffekt=Charging Power;städtid=Cleaning Time;tvn=TV
filmkväll=Movie Night;god=Good;morgon=Morning;natt=Night;kväll=Evening;nattläge=Night Mode;middag=Dinner;läsa=Reading;fest=Party;borta=Away;semester=Vacation;natt=Night;vakna=Wake Up;bio=Cinema;fokus=Focus;gäster=Guests;städning=Cleaning
kontakt=Plug|Smart Plug|Outlet;stickkontakt=Outlet|Plug;garageportsöppnare=Garage Door Opener;smart=Smart;smarta=Smart;stor=Big|Large;stort=Big|Large;liten=Small|Little;litet=Small|Little;ny=New;nytt=New;gammal=Old;gammalt=Old;vit=White;vitt=White;svart=Black;rund=Round;runt=Round;trådlös=Wireless;trådlöst=Wireless;bärbar=Portable;bärbart=Portable
främre=Front;bakre=Rear|Back;extra=Extra|Spare;röd=Red;rött=Red;ventil=Valve;vattenventil=Water Valve;huvudventil=Main Valve|Main Water Valve;bevattningsventil=Irrigation Valve|Sprinkler Valve;trädgårdsventil=Garden Valve;utekran=Outdoor Faucet|Outdoor Tap
sprinkler=Sprinkler|Sprinklers;vattenkran=Faucet|Tap;droppbevattning=Drip Irrigation;vattenspridarventil=Sprinkler Valve;lampor=Lights;personliga=Personal;uppgifter=Tasks;hushållssysslor=Chores|Household Chores;sysslor=Chores;arbete=Work;jobb=Work;mina=My;matvaror=Groceries
böcker=Books;presenter=Gifts;filmer=Movies;skola=School;renovering=Renovation;trädgårdsarbete=Yard Work|Garden Work;helgen=Weekend;resan=Trip;familjen=Family;inköpslista=Shopping List|Groceries;handlingslista=Shopping List|Grocery List;shoppinglista=Shopping List;att göra=To-do|To Do|Todo List;packlista=Packing List;städlista=Cleaning List;önskelista=Wish List;matlista=Food List;veckohandling=Weekly Shopping""")


class Translator:
    """Ett hems översättning: samma ord blir samma sak överallt i hemmet."""

    def __init__(self, areas, people, rnd):
        self.r, self.map, self.areas = rnd, {}, {}
        used = set()
        for a in areas:
            o = [x for x in AREA.get(a, []) if x not in used]
            if o:
                self.areas[a] = x = o[0] if len(o) == 1 or rnd.random() < .6 else rnd.choice(o)
                used.add(x)
                for k in (a, area_definite(a), compound(a.split()[-1]) if " " not in a else a, genitive(area_definite(a))):
                    self.map.setdefault(k.lower(), x)
        for k, v in THING.items():
            x = v[0] if len(v) == 1 or rnd.random() < .5 else rnd.choice(v)
            self.map.setdefault(k, x)
            if " " not in k:
                self.map.setdefault(definite(k).lower(), x)
        self.gen = {genitive(p).lower(): p + rnd.choice(["s", "'s"]) for p in people}

    def name(self, s, area):
        """'Taklampa kök' -> 'Kitchen Ceiling Light'. None om något ord saknar översättning."""
        ws, out, i = s.split(), [], 0
        while i < len(ws):
            for n in (3, 2, 1):
                k = " ".join(ws[i:i + n]).lower()
                if len(ws) >= i + n and k in self.map:
                    out.append(self.map[k])
                    i += n
                    break
            else:
                w = ws[i]
                if w.lower() in ("i", "på", "-"):
                    pass
                elif w.lower() in self.gen:
                    out.append(self.gen[w.lower()])
                elif w.isdigit() or w.isascii() and (w[0].isupper() or any(ch.isdigit() for ch in w)):
                    out.append(w)
                else:
                    return None
                i += 1
        out = [x for x in out if x]
        ea = self.areas.get(area)
        if ea and ea in out[1:] and self.r.random() < .8:
            out.remove(ea)
            out.insert(0, ea)
        s2 = " ".join(out)
        for w in ("Kitchen", "Hallway", "Bathroom", "Garden", "Garage"):
            s2 = s2.replace(f"{w} {w}", w)
        return s2 or None
