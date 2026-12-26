"""Ordförråd för datageneratorn. Ord i BANNED hålls utanför träningen, om man vill mäta hur modellen klarar
namn den aldrig har sett. Vid träningen av 1.2 var ett tjugotal ord spärrade."""
BANNED = ()                                             # till exempel ("sofflamp", "köksbänk")
S = lambda s: s.split()
VERBS = {a: (b, c) for a, b, c in (x.split("/") for x in S("""
tänd/tända/tänder släck/släcka/släcker slå/slå/slår sätt/sätta/sätter stäng/stänga/stänger starta/starta/startar dra/dra/drar
sänk/sänka/sänker höj/höja/höjer öka/öka/ökar minska/minska/minskar dimra/dimra/dimrar dimma/dimma/dimmar gör/göra/gör
ställ/ställa/ställer ändra/ändra/ändrar byt/byta/byter lås/låsa/låser öppna/öppna/öppnar spela/spela/spelar pausa/pausa/pausar
stoppa/stoppa/stoppar fortsätt/fortsätta/fortsätter hoppa/hoppa/hoppar tysta/tysta/tystar lägg/lägga/lägger skriv/skriva/skriver
ta/ta/tar bocka/bocka/bockar stryk/stryka/stryker avbryt/avbryta/avbryter kör/köra/kör aktivera/aktivera/aktiverar
dammsug/dammsuga/dammsuger städa/städa/städar skicka/skicka/skickar be/be/ber ge/ge/ger vrid/vrida/vrider skruva/skruva/skruvar
säg/säga/säger meddela/meddela/meddelar ropa/ropa/ropar visa/visa/visar läs/läsa/läser kolla/kolla/kollar berätta/berätta/berättar
fixa/fixa/fixar koppla/koppla/kopplar plocka/plocka/plockar avsluta/avsluta/avslutar återuppta/återuppta/återupptar
förläng/förlänga/förlänger korta/korta/kortar knäpp/knäppa/knäpper dämpa/dämpa/dämpar justera/justera/justerar
fäll/fälla/fäller rulla/rulla/rullar välj/välja/väljer lyft/lyfta/lyfter påminn/påminna/påminner väck/väcka/väcker
köp/köpa/köper ladda/ladda/laddar moppa/moppa/moppar nollställ/nollställa/nollställer låt/låta/låter kasta/kasta/kastar
sett/sätta/sätter tänn/tända/tänder släk/släcka/släcker stänger/stänga/stänger mata/mata/matar förbered/förbereda/förbereder
värm/värma/värmer kyl/kyla/kyler hjälp/hjälpa/hjälper parkera/parkera/parkerar upplys/upplysa/upplyser trigga/trigga/triggar""") )}
AREAS = S("""Kök Vardagsrum Sovrum Badrum Hall Kontor Källare Garage Vind Tvättstuga Entré Toalett Gästrum Barnrum Lekrum Matsal
Matrum Altan Balkong Uteplats Trädgård Gillestuga Bastu Förråd Klädkammare Arbetsrum Bibliotek Allrum Uterum Växthus Verkstad
Pannrum Teknikrum Terrass Loft Carport Gäststuga Stall Lada Farstu Skafferi Veranda Pool Spa Gym Hobbyrum Mediarum Musikrum
Hemmakontor Tvättrum Duschrum Wc Gästtoalett Ateljé Entre Vindsrum Walk-in-closet Snickeri Orangeri Serverrum Korridor Trapphus
Kapprum Tv-rum Spelrum Biorum Skrivrum Stuga Friggebod Attefallshus Brygga Uterum Loge Kallförråd Matkällare Vinkällare""")
AREAS += ["Stora sovrummet", "Lilla sovrummet", "Övre hallen", "Nedre hallen", "Övre badrummet", "Nedre badrummet", "Stora badrummet",
          "Lilla toaletten", "Barnens rum", "Master bedroom", "Kök och matplats", "Utomhus", "Baksidan", "Framsidan", "Utanför", "Ute",
          "Bilar", "Teknik", "Hemma", "Övrigt", "Energi", "Living room", "Bedroom", "Kitchen", "Sovrum 1", "Sovrum 2", "Sovrum 3",
          "Rum 1", "Rum 2", "Badrum uppe", "Badrum nere", "Hall uppe", "Hall nere", "Gamla köket"]
FLOORS = ["Övervåning", "Bottenvåning", "Nedervåning", "Källarplan", "Vindsvåning", "Entréplan", "Plan 1", "Plan 2", "Undervåning",
          "Mellanvåning", "Källarvåning", "Andra våningen", "Första våningen"]
PEOPLE = S("""Anna Erik Elsa Olle Maja Karin Lars Johan Lisa Emma Oskar Hugo Alma Alice Lucas Liam Wilma Ebba Nils Axel Astrid Vera
Signe Leo Noah Elias Sofia Klara Ida Sara Per Anders Mikael Maria Eva Kerstin Bengt Gunnar Ulf Stina Moa Tove Viktor Filip Isak Tuva
Saga Freja Molly Theo Adam Albin Arvid Ella Julia Linnea Agnes Selma Ester Malte Melvin Vincent Tilde Nova Ines Sixten Ture""")
LAMP = S("""lampa taklampa golvlampa bordslampa skrivbordslampa sänglampa nattlampa läslampa fönsterlampa vägglampa hörnlampa spotlight
ledlist ledslinga ljusslinga ljuskrona bänkbelysning takbelysning garderobslampa pendel plafond utelampa fasadbelysning
trädgårdsbelysning adventsstjärna ljusstake hyllbelysning spegelbelysning speglampa altanlampa bänklampa spishällslampa trapplampa
entrélampa nattlampa matbordslampa pianolampa byrålampa tvlampa kristallkrona lykta lavalampa ljusramp spotlist takspot
rislampa papperslampa akvariebelysning vitrinbelysning kökslampa hallampa sidolampa effektbelysning mysbelysning julbelysning
skrivbordsbelysning trappbelysning golvspot krukväxtlampa odlingslampa arbetslampa led-list led-slinga""")
FURN = S("""skrivbord bokhylla soffa säng matbord spegel tavla fönster trappa byrå garderob bänk hylla piano fåtölj vitrinskåp akvarium
soffbord diskbänk spis köksö barskåp sänggavel nattduksbord skänk hörn vägg tak ytterdörr dörr skåp tvättställ badkar dusch öppenspis
kamin krukväxt matplats läshörna trall staket uppfart flaggstång brevlåda""")
LIGHT_BRAND = ["Hue Go", "Hue Iris", "Hue Bloom", "Tradfri bulb", "Hue color lamp", "Hue white lamp", "Nanoleaf", "LIFX", "WLED", "Hue Play",
               "LED Ring", "Floor lamp", "Ceiling light", "Kitchen ceiling", "Desk lamp", "Bedside lamp", "Innr bulb", "Elgato Key Light",
               "Lightstrip", "Aqara T1", "Shelly dimmer", "Plejd dimmer", "Nattljus", "Myset", "Månen", "Solen", "Svampen", "Flamingon",
               "Eiffeltornet", "Regnbågen", "Globen", "Kaktusen", "Fyren"]
SWITCHES = S("""kontakt kontakt stickkontakt kaffebryggare motorvärmare julgran vattenkokare element luftfuktare avfuktare cirkulationspump poolpump fontän
router server skrivare dammsugare stereo förstärkare subwoofer projektor brödrost mikrovågsugn ugn torktumlare handdukstork värmekabel
elfilt luftrenare akvariepump bevattning vattenspridare laddstation billaddare vattenpump eluttag vägguttag grenuttag
terrassvärmare infravärme robotgräsklippare hönslucka staketaggregat larm siren nattläge gästläge semesterläge barnlås frånluft
espressomaskin kaffemaskin våffeljärn strykjärn värmefläkt byggfläkt datorskärm dator spelkonsol playstation xbox nas laddare
vinkyl kylskåp frys elcykelladdare båtladdare hoppborg jacuzzi badtunna bubbelpool spabad snökanon""")
FANS = S("fläkt takfläkt golvfläkt bordsfläkt köksfläkt badrumsfläkt frånluftsfläkt luftrenare ventilation")
COVERS = [("persienn", "blind"), ("rullgardin", "shade"), ("gardin", "curtain"), ("markis", "awning"), ("jalusi", "shutter"),
          ("garageport", "garage"), ("garageportsöppnare", "garage"), ("grind", "gate"), ("takfönster", "window"), ("rullgardin", "blind"), ("plisségardin", "blind"),
          ("mörkläggningsgardin", "curtain"), ("port", "garage"), ("fönster", "window"), ("dörr", "door"), ("lamellgardin", "curtain")]
SPEAKER_BRAND = ["Sonos One", "Sonos Beam", "Sonos Era 100", "HomePod", "Google Nest Mini", "Nest Hub", "Sonos", "Bose", "Marshall", "Echo Dot",
                 "Denon", "Yamaha", "Chromecast", "Apple TV", "Stereon", "Bubblan", "Burken", "Dosan", "Lådan", "Kuben", "Trumman", "Muttern",
                 "Pucken", "Skruven", "Kottar", "Räven", "Ugglan", "Fatet", "Tunnan", "Prylen", "Skålen", "Knappen", "Haken", "Spiken"]
GROUPS = ["Överallt", "Festen", "Nedervåningen", "Hela huset", "Uppe", "Nere", "Alla högtalare", "Kvällen", "Frukost", "Umgänge", "Gruppen"]
VAC = ["Dammsugare", "Robotdammsugare", "Dreame L10", "Dreame X40 Ultra", "iRobot Roomba", "Roomba", "Ecovacs", "Deebot", "Eufy X10", "Robban", "Dobby", "Rutger",
       "Städerskan", "Dammsugaren", "Xiaomi Vacuum", "Braava", "Mopprobot", "Narwal", "Bosse", "S7 MaxV", "Valetudo", "Neato D7"]
SCENES = ["Filmkväll", "Myskväll", "God morgon", "Middag", "Läsa", "Fest", "Avslappning", "Städning", "Soluppgång", "Natt", "Kväll", "Morgon",
          "Bio", "Fokus", "Jobba", "Romantik", "Julmys", "Vakna", "Lämna hemmet", "Kom hem", "Borta", "Semester", "Gäster", "Nattläge",
          "Fredagsmys", "Lugna gatan", "Party", "Arbetsljus", "Skymning", "Norrsken", "Tropisk natt", "Vinterkväll", "Matlagning", "Spela spel"]
SCRIPTS = ["Godnattrutin", "Morgonrutin", "Lås allt", "Kvällsrutin", "Städa huset", "Starta kaffet", "Mata katten", "Vattna blommorna",
           "Åka hemifrån", "Välkommen hem", "Väck barnen", "Panikläge", "Töm garaget", "Lämna hemmet rutin", "AI Morgonrutin", "Nattrutin"]
CARS = ["Volvo", "Tesla", "Polestar", "ID.4", "ID.3", "Kia", "Leaf", "Audi", "BMW", "Mercedes", "Zoe", "MG4", "Ioniq", "Niro", "XC40", "Model Y",
        "Model 3", "EV6", "Mustang", "Peugeot", "Cupra", "Skoda", "Golf", "Passat", "Saab", "Mazda", "Mini", "Fiat", "Bilen", "EX30", "Octavia",
        "Elbilen", "Taycan", "Megane", "Corsa", "Buzz", "Ariya", "Bigster", "Karoq", "Formentor", "Tavascan", "Elroq", "Ateca", "Leon"]
APPL = S("Diskmaskin Tvättmaskin Torktumlare Ugn Kylskåp Frys Spishäll Kaffemaskin Mikrovågsugn Vinkyl Torkskåp Tvättmaskinen Kombimaskin")
ARTISTS = """ABBA;Roxette;Veronica Maggio;Robyn;Avicii;Lars Winnerbäck;Lisa Nilsson;Ulf Lundell;Gyllene Tider;The Beatles;Queen;Metallica;
Taylor Swift;Coldplay;Bob Dylan;Miss Li;Laleh;Tomas Ledin;Evert Taube;Cornelis Vreeswijk;Hoffmaestro;Timbuktu;Ebba Grön;In Flames;Ghost;
First Aid Kit;Zara Larsson;Bo Kaspers Orkester;Mando Diao;The Cardigans;Europe;Pink Floyd;David Bowie;Rolling Stones;Iron Maiden;AC/DC;
Dolly Parton;Johnny Cash;Miles Davis;Mozart;Bach;Beethoven;Hov1;Molly Sandén;Darin;Benjamin Ingrosso;Kite;Thåström;Imperiet;Bruce Springsteen;
Nirvana;Radiohead;Adele;Ed Sheeran;Billie Eilish;Drake;Kendrick Lamar;Daft Punk;Depeche Mode;U2;Madonna;Prince;Michael Jackson;Elton John"""
ARTISTS = [a.strip() for a in ARTISTS.replace("\n", "").split(";")]
GENRES = """jazz;rock;klassisk musik;pop;hårdrock;julmusik;svensk pop;barnmusik;lugn musik;partymusik;blues;country;reggae;techno;ambient;
visor;dansband;filmmusik;lofi;pianomusik;träningsmusik;åttiotalsmusik;hiphop;opera;soul;indie;folkmusik;punk;metal;bossa nova;
P1;P2;P3;P4 Gotland;P4;radio;P3 Dokumentär;Sommar i P1;Ekot;nyheterna;Rix FM;Mix Megapol;Bandit Rock;Sommarplåga;min spellista;
Discover Weekly;mina favoriter;fredagslistan;topplistan;regnljud;vitt brus;godnattsagor;Mamma Mia;Dancing Queen;Bohemian Rhapsody;
en podd;senaste avsnittet av Alex och Sigge;Lill-Babs;något lugnt;något glatt;lite musik att städa till;mysig musik;romantisk musik"""
GENRES = [a.strip() for a in GENRES.replace("\n", "").split(";")]
ITEMS = """mjölk;bröd;smör;ost;ägg;kaffe;te;socker;mjöl;ris;pasta;tomater;gurka;lök;vitlök;potatis;morötter;äpplen;bananer;apelsiner;
citroner;yoghurt;fil;grädde;gräddfil;kyckling;köttfärs;korv;bacon;lax;torsk;räkor;sill;kaviar;knäckebröd;havregryn;müsli;flingor;
juice;läsk;öl;vin;glögg;pepparkakor;choklad;godis;chips;popcorn;glass;blöjor;toalettpapper;hushållspapper;diskmedel;tvättmedel;
schampo;tandkräm;tvål;batterier;glödlampor;ljus;tändstickor;servetter;bakpulver;jäst;salt;peppar;olivolja;rapsolja;vinäger;senap;
ketchup;majonnäs;soja;kokosmjölk;linser;kikärtor;vita bönor;tofu;halloumi;fetaost;parmesan;mozzarella;creme fraiche;keso;sallad;spenat;
broccoli;blomkål;paprika;champinjoner;avokado;ingefära;koriander;basilika;persilja;dill;hallon;blåbär;jordgubbar;vindruvor;päron;melon;
kattmat;hundmat;kattsand;aluminiumfolie;plastfolie;bakplåtspapper;soppåsar;fryspåsar;havredryck;sojamjölk;laktosfri mjölk;glutenfritt bröd;
falukorv;blodpudding;pannkakor;sylt;honung;nutella;jordnötssmör;nötter;russin;kanel;kardemumma;vaniljsocker;florsocker;mandelmassa;
bubbelvatten;mineralvatten;alvedon;plåster;solkräm;rakblad;deodorant;tomatpuré;buljong;tacokrydda;tortillabröd;nachos;salsa;
hackade tomater;hela tomater;passerade tomater;rökt skinka;riven ost;torkad frukt;torkade aprikoser;frysta ärtor;frysta bär;rostade nötter;malen kaffe;färsk pasta;färska räkor;stekt lök;röd paprika;gröna oliver;svarta bönor;vispgrädde;kokt skinka;varm korv;mörk choklad;mjuk tunnbröd;röda linser;rökt lax;skivad skinka;leverpastej;prästost;västerbottensost;rödbetor;kålrot;palsternacka;purjolök;squash;aubergine"""
ITEMS = [a.strip() for a in ITEMS.replace("\n", "").split(";")]
QTY = ["två paket", "ett paket", "en liter", "2 liter", "ett kilo", "en burk", "tre burkar", "lite", "mer", "en påse", "några", "två", "sex", "ett dussin",
       "en flaska", "500 gram", "fyra", "massor av", "ekologisk", "extra", "en ask", "ett nät", "halvkilo", "mera", "ny"]
LISTS = ["Att fixa", "Att köpa", "Att handla", "Att packa", "Att ta med", "Handla", "Köpa", "Fixa", "Sommarstugan", "Projekt", "Inköpslista", "Handlingslista", "Shoppinglista", "Att göra", "Todo", "Packlista", "ICA", "Matlista", "Städlista", "Önskelista", "Veckohandling", "Shopping list", "Jullista", "Personliga uppgifter", "Hushållssysslor", "Sysslor", "Arbete", "Jobb", "Mina uppgifter",
         "Matvaror", "Böcker", "Presenter", "Filmer", "Skola", "Renovering", "Trädgårdsarbete", "Helgen", "Resan", "Familjen", "Bokönskemål", "Semesterplaner", "Reservdelar", "Städschema", "Läxor", "Bygget", "Båten"]
TASKS = ["ring tandläkaren", "betala hyran", "boka däckbyte", "vattna blommorna", "klipp gräset", "köp present till mamma", "byt lakan", "rensa förrådet",
         "lämna paketet", "beställa ved", "tvätta bilen", "maila skolan", "hämta kemtvätten", "måla staketet", "rensa hängrännorna", "sota skorstenen"]
TASKS += ["dammsug hallen", "skriv rapporten", "ring mormor", "beställ glasögon", "boka tvättid", "läs kapitel tre", "vika tvätten", "gå ut med soporna", "laga cykeln", "skicka fakturan", "förnya passet", "byt glödlampa i hallen",
          "köp en ny lampa", "tvätta", "diska", "städa garderoben", "boka frisör", "öva piano", "plugga matte", "slänga kartonger", "ringa försäkringsbolaget", "plantera om orkidén"]
TNAMES = S("""pizza pasta ägg potatis ugn tvätt te kaffe ris bröd deg kaka bulle kyckling lax gröt soppa korv vila träning plugg läxa meditation grill
bastu yoga lunch rast paus disk tårta gratäng lasagne fisk kött tandborstning skärmtid pannkaka""")
MESSAGES = ["maten är klar", "vi åker om fem minuter", "middagen är serverad", "det är dags att gå och lägga sig", "någon står vid dörren", "jag är snart hemma",
            "kom ner nu", "frukosten står på bordet", "bussen går snart", "det är läggdags", "tvätten är klar", "kan alla komma till köket", "vi börjar filmen nu",
            "nu är det fika", "borsta tänderna", "mormor är här", "jag går ut med hunden", "stäng av datorerna", "klä på er", "det är städdags"]
JUNK = ["Mjukvaruversion", "Uppdatering tillgänglig", "Signalstyrka", "Wifi-signal", "Uptime", "IP-adress", "Senast sedd", "RSSI", "Firmware", "Starta om",
        "Identifiera", "Min RPS", "Kurvlutning", "Drifttid", "Total drifttid", "Fel", "Status", "Spänning L1", "Ström L1", "Ström L2", "Ström L3", "Läge",
        "Program", "Känslighet", "Segment 1", "Huvudljus", "Mute", "Assistent", "Batterispänning", "Länkkvalitet", "Kalibrering", "LED", "Backup",
        "Restart", "Power on behavior", "Indicator mode", "Child lock", "Fjärrstart", "Fjärrmanövrering", "Anslutning", "Update", "Diagnostik"]
JUNKDEV = ["shellyplug-s-{h}", "NIBE F1245", "Aqara FP2", "Mm-wave sensor", "Pixel 8", "iPhone", "Samsung Galaxy", "IVT Värmepump", "Nibe S735", "Zigbee2MQTT Bridge", "UniFi Switch",
           "Synology", "Plejd", "Easee", "Zaptec Go", "Growatt", "Fronius", "Ferroamp", "Netatmo", "Sensibo", "HP LaserJet", "ESP32 {h}", "Voice PE {h}", "SwitchBot {h}",
           "Thermia Atlas", "Bosch Compress", "Mitsubishi luftvärmepump", "Daikin", "Panasonic", "Frånluftsvärmepump"]
UNK_Q = ["vad heter huvudstaden i {c}", "hur många invånare har {c}", "vem uppfann {n}", "vad betyder {n0}", "hur stavas {n0}", "hur lagar man {i}",
         "hur länge ska man koka {i}", "berätta om {c}", "berätta en saga om {n0}", "ring {p}", "ring till {p}", "skicka ett meddelande till {p}", "sms:a {p}",
         "vad är meningen med livet", "vem är statsminister i {c}", "vad kostar {n0}", "hur gammal är {p}", "vad är {num} gånger {num}", "vad är {num} plus {num}",
         "översätt {n0} till engelska", "vad heter {n0} på tyska", "vem vann matchen igår", "vad händer i världen", "vad finns det för restauranger i närheten",
         "boka ett bord för {num} personer", "hur kommer jag till {c}", "hur långt är det till {c}", "vad är en {n0}", "varför är himlen blå", "vad äter en {n0}",
         "kan du skriva en dikt om {n}", "vad ska jag laga med {i}", "ge mig ett recept på {i}", "hur många kalorier är det i {i}", "är {i} nyttigt",
         "när går nästa buss", "när föddes {p}", "hur firar man midsommar", "beställ en taxi", "vad går det på bio", "vad är det på tv ikväll",
         "läs upp mina mejl", "vad har jag i kalendern på fredag", "lägg in ett möte på måndag klockan {num}", "vad ska jag ha på mig idag", "vad tycker du om {n}",
         "vad är roten ur {num}", "hur många centimeter är en tum", "vem skrev {n}", "var ligger {c}", "vad är {c} känt för", "har du några syskon", "gillar du {i}",
         "när är det påsk", "vilken färg har {n}", "hjälp mig med läxan", "vad är skillnaden mellan {n0} och {n0}", "hur byter man {n0}", "kan {n0} flyga",
         "vem är {p}", "var är mina nycklar", "varför skäller hunden", "vilken film ska vi se", "hur mår {p}", "vad gjorde du igår", "spärra mitt kort"]
UNK_S = ["{n} är {adj}", "jag köpte en ny {n0} igår", "{p} sa att {n} är {adj}", "vi måste prata om {n}", "jag tycker att {n} är {adj}", "det var {adj}t", "har du sett {n}",
         "{p} kommer på {day}", "nej jag tror inte det", "ja men precis", "jag hör inte hemma här", "det är mörkt ute nu", "han släckte lampan och gick", "hon tände ett ljus", "vi brukar ha tänt i köket på kvällen", "det var så kallt i går", "han spelade {n} hela natten", "{p} säger att vi ska {n}", "jag ska säga till honom", "det går att höja {n} senare", "vi stänger klockan sju", "de öppnar {n} på {day}", "hon låste {n} och gick", "musiken var {adj}", "jag tände {n} i morse", "lampan i hallen är {adj}", "ska vi köpa en ny {n0} till köket", "vem släckte lampan", "varför är {n} tänd", "du måste släcka efter dig {p}", "glöm inte att släcka sa hon", "låt oss säga att {n} är {adj}", "vad sa du", "okej då gör vi så", "det är {p} som har {n}", "jag vet inte riktigt",
         "ska vi äta snart", "{p} var {in_a} förut", "jag glömde {n} {in_a}", "det luktar konstigt {in_a}", "vi målade om {in_a} förra året", "lampan jag köpte var {adj}",
         "{p} sitter {in_a} och läser", "nu börjar matchen", "det var en gång en {n0}", "och nu till vädret i {c}", "regeringen vill höja skatten", "kan du hämta {n} {in_a}",
         "jag har inte tid nu", "hon sa att hon skulle ringa", "vi ses på {day}", "klockan ringde {num} gånger", "tänk om det hade varit {adj}t", "sluta nu", "kom hit",
         "akta dig för {n}", "hur gick det i skolan", "det är inte klokt", "jaha", "mm", "va", "öh", "alltså jag menar", "vi har ingen {n0} kvar tror jag", "ha ha ha",
         "ge mig {n}", "var har du lagt {n}", "{p} ska måla {n}", "titta vad fin {n} är", "jag är så trött", "är du hungrig", "vem har ätit upp {n}"]
ADJ = S("fin dålig stor liten röd gammal konstig trasig snygg dyr billig tung rolig tråkig varm kall hemsk otrolig vacker god sur")
CITIES = S("Frankrike Norge Danmark Finland Tyskland Spanien Italien Japan Kina Brasilien Kanada Stockholm Göteborg Malmö Visby Paris London Berlin Rom Oslo Köpenhamn Egypten Indien Mexiko Island Kreta Uppsala Lund Kiruna")
DAYSW = S("måndag tisdag onsdag torsdag fredag lördag söndag")
