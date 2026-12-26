# Tjelvar

Styr Home Assistant på vanlig svenska. En liten modell läser vad som finns i ditt hem, tolkar vad du säger och gör det. Allt körs på processorn i Home Assistant: inget grafikkort, inget moln, ingen Ollama.

*English: a small Swedish-only voice model for Home Assistant (10M parameters, trained from scratch). It runs inside Home Assistant on the CPU and works as a conversation agent for Assist.*

> **Beta.** Bara provad i ett riktigt hem hittills, med Home Assistant 2026.3 och 2026.10 i testerna. Säg till om något blir fel, så blir den bättre.

## Vad du kan säga

- "tänd i köket och släck i vardagsrummet"
- "det är mörkt här", "släck allt utom i hallen"
- "dimra golvlampan till tjugo procent", "gör sovrummet varmvitt"
- "det är kallt hos Elsa", "sätt värmen på 21 grader"
- "hur mycket batteri har Volvon?" och sedan "hur långt kommer den?"
- "är ytterdörren låst?", "är något fönster öppet?"
- "starta dammsugaren", "skicka hem gräsklipparen", "fäll ut markisen till hälften"
- "lägg till mjölk och ägg på inköpslistan", "ta bort mjölk"
- "sätt en timer på tio minuter", "spela jazz i köket"

Rummen och prylarna får gärna ha engelska namn. Säger du "tänd i köket" hittar den Kitchen.

## Installera

Kräver Home Assistant 2026.3.2 eller senare.

**Med HACS**

1. HACS → menyn uppe till höger → **Anpassade repon**. Klistra in `https://github.com/Dangerswede/tjelvar` och välj typen Integration.
2. Installera Tjelvar och starta om Home Assistant.

**Utan HACS:** kopiera mappen `custom_components/tjelvar` till `custom_components` i din `config`-mapp och starta om.

**Sedan**

1. Inställningar → Enheter och tjänster → Lägg till integration → **Tjelvar**.
2. Inställningar → Röstassistenter → välj Tjelvar som samtalsagent och svenska som språk.
3. Exponera de prylar du vill styra för Assist. Tjelvar ser bara dem.
4. Valfritt: välj en reservagent i Tjelvars inställningar, till exempel en språkmodell. Den får frågor som inte handlar om hemmet.

Pratar du med en högtalare och allt du styr finns i samma rum svarar Tjelvar bara "Klart". Frågor, värme, lås och dammsugare får alltid hela svaret. Vill du ha hela svaret jämt stänger du av det i Tjelvars inställningar.

## Hur bra är den?

| Mått | Tjelvar | Home Assistants inbyggda svenska tolk |
|---|---|---|
| 88 vardagsmeningar i tre påhittade hem, skrivna innan modellen tränades för dem | **95,5 %** | 10,2 % |
| 75 meningar i tre andra hem, som använts för att hitta fel | 100 % | 25,3 % |
| Home Assistants egna svenska testmeningar, halvan som inte använts i utvecklingen (402 st) | 88,3 % | 95,3 %* |
| Nya kommandon i slumpade hem (1 500 st) | 98,5 % | – |
| Vanliga svenska meningar som av misstag hade ändrat något hemma (1 500 st) | 0,6 % | – |

Rätt betyder samma åtgärd på samma enheter med samma värden, i alla led av meningen.
95,5 % är första körningen. Sedan rättades några av felen, och på samma meningar blir det nu 96,6 %.
*De meningarna är skrivna för just den inbyggda tolken.

**Ta siffrorna med en nypa salt.** Testmeningarna är skrivna av samma AI som byggde modellen, och de är skriven text, inte tal. I ditt hem kan det bli både bättre och sämre.

Svarstiden är omkring 10 ms per mening på en serverprocessor. Raspberry Pi och Home Assistant Green är inte provade.

## Säkerhet

- Lås och portar öppnas bara efter ett ja. Det går att stänga av.
- Är modellen osäker frågar den "Menade du …?" i stället för att gissa.
- Den kan bara peka på saker som finns i hemmet, så den kan inte hitta på en enhet.
- Svaren byggs av verkliga tillstånd. Modellen formulerar dem inte själv.
- Inget skickas ut ur huset, om du inte själv väljer en reservagent eller musiktjänst som gör det.

## Det den inte kan

- Föra samtal eller svara på frågor om världen. Det gör reservagenten.
- Klockslag, som "tänd klockan sju".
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

Modellen läser en mening i taget. "Den" och "och Kian?" skrivs om med det man nyss talade om innan meningen tolkas.

## Vad som finns var

| Mapp | Innehåll |
|---|---|
| `custom_components/tjelvar` | Integrationen. `core/` är en kopia av `tjelvar/` plus vikterna och skrivs av `pack.sh` |
| `tjelvar/` | Modellens körning, textbehandling, hemmet och svaren |
| `train/` | Datagenerator, modell i PyTorch och träning. `vikter.pt` är startpunkten för vidare träning |
| `eval/` | Testhem och mätning |
| `tests/` | Tester som kör integrationen i en riktig Home Assistant |
| `web/` | En testsida där samma modell körs i webbläsaren |

## Utveckla

```bash
pip install pytest-homeassistant-custom-component && python tests/krav.py | xargs pip install
pytest -q
```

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
