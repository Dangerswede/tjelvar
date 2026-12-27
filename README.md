# Tjelvar

Styr Home Assistant på vanlig svenska. En liten modell läser vad som finns i ditt hem, tolkar vad du säger och gör det. Allt körs på processorn i Home Assistant: inget grafikkort, inget moln, ingen Ollama.

*English: a small Swedish-only voice model for Home Assistant (10M parameters, trained from scratch). It runs inside Home Assistant on the CPU and works as a conversation agent for Assist.*

> **Beta.** Bara provad i ett riktigt hem hittills, med Home Assistant 2026.3, 2026.10 och 2026.12 i testerna. Säg till om något blir fel, så blir den bättre.

## Vad du kan säga

- "tänd i köket och släck i vardagsrummet"
- "det är mörkt här", "släck allt utom i hallen"
- "dimra golvlampan till tjugo procent", "gör sovrummet varmvitt"
- "det är kallt hos Elsa", "sätt värmen på 21 grader"
- "hur mycket batteri har Volvon?" och sedan "hur långt kommer den?"
- "är ytterdörren låst?", "är något fönster öppet?"
- "starta dammsugaren", "skicka hem gräsklipparen", "fäll ut markisen till hälften"
- "vattna trädgården", "är tvn igång eller pausad?", "hur hög är volymen?"
- "lägg till mjölk och ägg på inköpslistan", "ta bort mjölk"
- "sätt en timer på tio minuter", "spela jazz i köket"

**Senare**

- "släck i köket klockan elva", "tänd i hallen varje vardag klockan sju"
- "tänd fasadbelysningen en halvtimme före solnedgången varje dag"
- "släck allt när alla har gått", "tänd i hallen varje gång ytterdörren öppnas"
- "tänd i hallen när någon kommer hem om det är mörkt"
- "tänd i hallen i fem minuter varje gång det blir rörelse i hallen"
- "tänd i köket mellan sju och nio varje vardag", "sätt på fläkten i en halvtimme"
- "släck i hallen när det inte har varit någon i hallen på tio minuter"
- "säg till när tvätten är klar", "släck i köket när diskmaskinen är klar"
- "höj värmen om det är kallare än 18 grader i sovrummet"
- "väck mig klockan sju", "påminn mig klockan sex om att ställa ut soporna"
- "vad har du planerat?", "väck mig inte på måndag", "ta bort alla planer"

Svaret läser alltid upp tiden. Blev den fel säger du "nej" eller "nej, klockan åtta".

Planerna är Tjelvars egna och inte automationer i Home Assistant. Du hittar dem genom att fråga "vad har du planerat?", eller i attributet `planerat` på Tjelvars enhet.

**Kalendern**

- "vad har jag i kalendern imorgon?", "när är tandläkaren?", "är jag ledig på fredag?"
- "boka frisör på onsdag klockan tio", "boka fotboll varje tisdag klockan sex"
- "flytta tandläkaren till måndag klockan två", "avboka middagen med Elsa"

Rummen och prylarna får gärna ha engelska namn. Säger du "tänd i köket" hittar den Kitchen.

## Installera

Kräver Home Assistant 2026.3.2 eller senare.

**Home Assistant 2026.11 eller senare: med Marketplace**

Det som förut hette HACS är inbyggt och heter Marketplace.

1. Inställningar → **Marketplace**. Första gången får du godkänna att innehållet kommer från andra än Home Assistant.
2. Välj **Add from link** (lägg till från länk) och klistra in `https://github.com/Dangerswede/tjelvar`. Första gången kopplar du ett GitHub-konto. Du godkänner på GitHub och skriver inget lösenord i Home Assistant.
3. Installera Tjelvar. Starta om om Home Assistant ber om det.

Marketplace visas bara för administratörer.

**Äldre Home Assistant: med HACS**

1. HACS → menyn uppe till höger → **Anpassade repon**. Klistra in `https://github.com/Dangerswede/tjelvar` och välj typen Integration.
2. Installera Tjelvar och starta om Home Assistant.

**För hand:** kopiera mappen `custom_components/tjelvar` till `custom_components` i din `config`-mapp och starta om.

**Sedan**

1. Inställningar → Enheter och tjänster → Lägg till integration → **Tjelvar**.
2. Inställningar → Röstassistenter → välj Tjelvar som samtalsagent och svenska som språk.
3. Exponera de prylar du vill styra för Assist. Tjelvar ser bara dem. Kalendrar och personer är inte exponerade från början. De behövs för kalendern och för "när någon kommer hem".
4. Valfritt: välj en reservagent i Tjelvars inställningar, till exempel en språkmodell. Den får frågor som inte handlar om hemmet.

Pratar du med en högtalare och allt du styr finns i samma rum svarar Tjelvar bara "Klart". Frågor, värme, lås och dammsugare får alltid hela svaret. Vill du ha hela svaret jämt stänger du av det i Tjelvars inställningar.

## Hur bra är den?

209 meningar i 34 hem som andra har hittat på, från [home-assistant-datasets](https://github.com/allenporter/home-assistant-datasets) och Home Assistants egna testmeningar:

| Hemmets namn på rum och prylar | Tjelvar 1.3 | Tjelvar 1.2.2 | Home Assistants inbyggda svenska tolk |
|---|---|---|---|
| Svenska | **90,0 %** | 80,9 % | 41,1 % |
| Engelska | **85,2 %** | 72,7 % | 6,7 % |

Rätt betyder att exakt det som skulle ändras i hemmet ändrades och inget annat. Frågan före lås och portar var avstängd. Testet låstes innan version 1.3 skrevs, och siffrorna är från första körningen. Efteråt lades en spärr till mot att styra fel sorts sak. Med den blir det 90,0 och 87,1 %, och version 1.5 ger samma resultat.

**Ta siffrorna med en nypa salt.** Hemmen är andras, men meningarna är översatta till svenska av samma AI som byggde modellen. De är skriven text, inte tal. I ditt hem kan det bli både bättre och sämre.

<details>
<summary>Fler mätningar</summary>

| Mått | Tjelvar 1.3 | Inbyggd svensk tolk |
|---|---|---|
| home-assistant-datasets, assist (95 st, svenska namn) | 84,2 % | 24,2 % |
| home-assistant-datasets, assist-mini (50 st, svenska namn) | 88,0 % | 28,0 % |
| home-assistant-datasets, frågor (38 st, varav 13 om kalendrar) | 71,1 % (1.5) | 2,6 % |
| 88 egna meningar i tre påhittade hem | 97,7 % | 10,2 % |
| Home Assistants egna svenska testmeningar, halvan som inte använts i utvecklingen (402 st) | 90,5 % | 95,3 %* |
| Vanliga svenska meningar som av misstag hade ändrat något hemma (1 500 st) | 0,5 % | – |

De tre första raderna har använts för att hitta fel, så de siffrorna är för snälla. Där frågar Tjelvar också innan den öppnar lås och portar, och det räknas som fel. Utan de frågorna blir de två första 87,4 och 96,0 %. De egna meningarna gav 95,5 % första gången de kördes, med version 1.2.

*De meningarna är skrivna för just den inbyggda tolken.

Klockslag, villkor och kalender är mätta med 402 egna meningar, i åtta omgångar. Första gången de kördes blev 357 rätt (88,8 %). Sämst gick en omgång om start och slut som skrevs när koden var klar, 27 av 38. Sedan rättades felen, och 22 rader fick nytt facit. Nu blir alla rätt, men då är de inte längre ett prov. Samma AI skrev både meningarna och koden, så vänta dig fler fel i verkligheten.

</details>

Svarstiden är omkring 10 ms per mening på en serverprocessor. Raspberry Pi och Home Assistant Green är inte provade.

## Säkerhet

- Lås och portar öppnas bara efter ett ja. Det går att stänga av.
- Finns det flera lås frågar den vilket du menar. "Lås upp dörren" låser inte upp alla.
- Ska ett lås öppnas senare frågar den när du säger det, inte när det är dags.
- Går tiden eller villkoret inte att förstå gör den inget alls, hellre än att göra det på en gång.
- Det som är planerat finns kvar efter en omstart. Var Home Assistant avstängt mer än fem minuter förbi klockslaget görs det inte i efterhand. Då får du en notis, och likaså om något inte gick att göra.
- Något som ska vara på en stund stängs av igen också om Home Assistant startas om under tiden. Lås och garageportar öppnas aldrig av sig själva när tiden är slut.
- Händelser i kalendern läggs in, flyttas och tas bort först efter ett ja. Av det som återkommer ändras bara den gång du säger.
- En fråga ändrar aldrig något: "är musiken pausad?" pausar inte musiken.
- Är modellen osäker frågar den "Menade du …?" i stället för att gissa.
- Den kan bara peka på saker som finns i hemmet, så den kan inte hitta på en enhet.
- Svaren byggs av verkliga tillstånd. Modellen formulerar dem inte själv.
- Inget skickas ut ur huset, om du inte själv väljer en reservagent eller musiktjänst som gör det.

## Det den inte kan

- Föra samtal eller svara på frågor om världen. Det gör reservagenten.
- Vänta på en maskin som inte syns i Home Assistant. Den behöver visa status, sluttid eller effekt, till exempel genom en smart kontakt. Avbryts programmet kan det räknas som klart.
- Fler än två villkor på en gång, eller "annars".
- Väcka eller påminna i webbläsaren. Det kräver en högtalare eller telefon som kan ringa. Ha en annan väckarklocka också när det är viktigt.
- Ändra i kalendrar som Home Assistant bara kan läsa. I CalDAV går det att lägga in men inte att flytta eller ta bort. I Google följer inbjudna inte med när något flyttas.
- Styra hemlarm.
- Spela en viss artist eller låt utan en spelare som går att söka i. Det brukar kräva Music Assistant.
- Städa ett enskilt rum, om inte dammsugarens integration stöder `vacuum.clean_area`.

## Blev det fel?

[Skapa ett ärende](https://github.com/Dangerswede/tjelvar/issues/new/choose) med meningen, svaret och vad som borde ha hänt. Ärenden är öppna för alla, så byt ut personnamn.

## Så fungerar den

| Del | Vad |
|---|---|
| Ord | Frysta svenska ordvektorer (floret, 300→128 dim, int8) och egna tränade n-gram på stavning och ljud |
| Hem | Varje enhet och rum kodas för sig med en transformer. Sparas tills något byter namn eller rum |
| Mening | 4 lager självuppmärksamhet och korsuppmärksamhet mot alla namnord i hemmet |
| Svar | 3 lager avkodare. Varje steg väljer bland fasta symboler, saker i hemmet eller ord i meningen |
| Grammatik | Ogiltiga symbolföljder har sannolikhet noll |

`d=256`, 8 huvuden, SwiGLU, RMSNorm, relativ positionsbias, 10,1 miljoner parametrar. Körs i ren NumPy.

En pekare väljer en plats i listan över prylar i stället för att skriva ut ett namn. Därför fungerar en ny lampa utan omträning.

Träningsmeningarna är genererade: slumpade hem, med svensk böjning inlärd ur UniMorph. Verkliga meningar ur Talbanken och Europarl lär modellen vad som *inte* är kommandon.

Klockslag, dagar och villkor läses av regler, inte av modellen. Resten av meningen är ett vanligt kommando. Villkoret görs om till en fråga som modellen redan kan: "om altandörren är öppen" blir "är altandörren öppen".

Modellen läser en mening i taget. "Den" och "och Kian?" skrivs om med det man nyss talade om innan meningen tolkas.

## Vad som finns var

| Mapp | Innehåll |
|---|---|
| `custom_components/tjelvar` | Integrationen. `core/` är en kopia av `tjelvar/` plus vikterna och skrivs av `pack.sh` |
| `tjelvar/` | Modellens körning, textbehandling, hemmet och svaren |
| `train/` | Datagenerator, modell i PyTorch och träning. `vikter.pt` är startpunkten för vidare träning |
| `eval/` | Testhem och mätning. `python -m eval.planer` mäter klockslag, villkor och kalender |
| `tests/` | Tester som kör integrationen i en riktig Home Assistant |
| `web/` | En testsida där samma modell körs i webbläsaren |

## Utveckla

```bash
pip install pytest-homeassistant-custom-component numpy && python tests/krav.py | xargs pip install
pytest -q
```

För Home Assistant 2026.11 och senare heter testpaketet `pytest-homeassistant`.

Träna vidare:

```bash
pip install torch numpy pyyaml
mkdir -p ../ext/ep
git clone --depth 1 https://github.com/UniversalDependencies/UD_Swedish-Talbanken ../ext/UD_Swedish-Talbanken
(cd ../ext/ep && curl -sLO https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/europarl_raw.zip && unzip -q europarl_raw.zip)
python train/build.py data 40 100 1                             # en miljon exempel
python train/fit.py ny 2000 data=data lr=2e-4 init=vikter.pt
python train/export.py runs/ny/last.pt tjelvar.npz && ./pack.sh tjelvar.npz
python -m eval.andra_hem tjelvar.npz -v                         # felanalys
python -m eval.nya_hem tjelvar.npz                              # slutmätning, kör sällan
```

Testsidan: `python -m train.export_web tjelvar.npz modell.bin && python web/build.py modell.bin web/res.json site`

`train/learn_morph.py` och `train/floret_pca.py` återskapar böjningsreglerna och ordvektorerna. Färdiga filer följer med.

## Licens

Koden har MIT-licens. Språkdata och vikter har CC BY-SA 4.0, eftersom de bygger på öppna språkresurser med den licensen. Se [NOTICE.md](NOTICE.md).

Tjelvar är ett fristående projekt och har ingen koppling till Home Assistant eller Nabu Casa. Koden är till stor del skriven med AI.

Namnet kommer från Gutasagan: Tjelvar var den som hittade Gotland och tog dit elden.
