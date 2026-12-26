# Licenser och underlag

**Koden** har MIT-licens, se `LICENSE`.

**Språkdata och vikter** har licensen [Creative Commons Erkännande-DelaLika 4.0 (CC BY-SA 4.0)](https://creativecommons.org/licenses/by-sa/4.0/legalcode.sv), eftersom de bygger på underlag med den licensen. Det gäller:

- `custom_components/tjelvar/core/tjelvar.npz` och `vikter.pt` (modellens vikter)
- `tjelvar/morph_rules.json`, kopian i `custom_components/tjelvar/core/` och `train/nouns.json` (böjningar)

## Underlag

| Källa | Licens | Används till |
|---|---|---|
| [UniMorph, svenska](https://github.com/unimorph/swe) | CC BY-SA 3.0 | Böjningsregler och substantiv |
| [UD Swedish Talbanken](https://github.com/UniversalDependencies/UD_Swedish-Talbanken) | CC BY-SA 4.0 | Vanliga meningar som inte är kommandon, i träningen |
| Europarl, svenska (via NLTK) | Fri att använda | Samma sak |
| [spaCy sv_core_news_md, floret-vektorer](https://github.com/explosion/spacy-models) | CC0 för vektorerna | Ordvektorer: `train/floret_q.npz` och i vikterna |
| [FrequencyWords](https://github.com/hermitdave/FrequencyWords) | CC BY-SA 4.0 | Urval av vanliga ord |
| [Home Assistant intents](https://github.com/home-assistant/intents) | CC BY 4.0 | Enbart mätning, ingår inte i repot |
| [home-assistant-datasets](https://github.com/allenporter/home-assistant-datasets) och [home-assistant-synthetic-home](https://github.com/allenporter/home-assistant-synthetic-home) | Apache 2.0 respektive MIT | Enbart mätning, ingår inte i repot |
| UD Swedish LinES och PUD | CC BY-NC-SA, CC BY-SA | Enbart mätning, ingår inte i repot |

Böjningsreglerna är inlärda ur UniMorph och omarbetade. Vikterna är tränade på genererade meningar tillsammans med meningar ur Talbanken och Europarl.
