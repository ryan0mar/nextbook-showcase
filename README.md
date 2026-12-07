# Nextbook – læringsvideoer laget av AI, og kvalitetssikring med RAG

Nextbook var en digital læringsplattform for videregående skole. I 2025–2026 utviklet jeg en innholdspipeline som lager kurs automatisk ut fra læreplanen og offentlige kilder. Dette repoet viser to deler av den:

1. **Fra læreplan til ferdig læringsvideo med én kommando** (oktober 2025)
2. **RAG og kvalitetssikring:** modellen skriver ut fra riktig kildetekst, og innholdet sjekkes mot kompetansemålene (november 2025–mars 2026)

Begge demoene kjører uten API-nøkler, på lagrede resultater fra den gang.

## Slik så det ut

[![Forhåndsvisning av videoen «Likninger»: alle 14 lysbildene](docs/bilder/likninger_forhandsvisning.gif)](docs/original/likninger_2025-10-12.mp4)

*Forhåndsvisning uten lyd, 1,6 sekunder per lysbilde. Klikk for hele videoen.*

[**▶ Se hele videoen med lyd (5 min, MP4)**](docs/original/likninger_2025-10-12.mp4). «Likninger» i Matematikk 1P, generert 12. oktober 2025, uten at noen har redigert den. Lysbildetekst og manus er skrevet av modellen. Stemmen er en norsk stemme fra ElevenLabs.

Samme ettermiddag laget pipelinen 14 slike videoer for Matematikk 1P, til sammen 59 minutter. Videofilene er tidsstemplet mellom 15:17 og 16:19.

## 1. Videopipelinen

```
nextbook-video generate --course MAT08-01
```

| Steg | Hva skjer | Verktøy |
|---|---|---|
| 1 | Henter læreplanen | UDIR sitt API |
| 2–4 | Finner faget og henter fagartikler | NDLA sitt API |
| 5 | Bygger kursstrukturen ut fra hvor artiklene ligger i NDLA | Regelbasert |
| 6 | Skriver 12–15 lysbilder med manus per undermodul, styrt av en pedagogisk profil | GPT-4o, strukturert output |
| 7 | Lager figurer for regneeksempler | matplotlib |
| 8 | Leser inn manuset | ElevenLabs, med OpenAI TTS som reserve |
| 9 | Gjør lysbildene om til bilder | HTML og Playwright |
| 10 | Setter bilde og lyd sammen til video | MoviePy og ffmpeg |
| 11 | Laster opp for strømming | Mux |

Hvert steg lagrer resultatet sitt og hoppes over neste gang. Dermed kan pipelinen stoppes og fortsettes, og et enkelt steg kan kjøres på nytt.

Koden ligger i [`nextbook_video/`](nextbook_video/). Gangen i pipelinen styres av [`orchestrator.py`](nextbook_video/orchestrator/orchestrator.py). Den pedagogiske profilen som styrer lysbildene, ligger i [`config/pedagogical_profiles/`](config/pedagogical_profiles/matematikk_profil.md).

### Kjør demoen

Krever Python 3.11+ og ffmpeg.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
playwright install chromium

cp -r examples output
nextbook-video generate --course MAT08-01 --steps 5-10 --skip-context-check
```

`examples/` inneholder resultatene fra steg 5–8 den 12. oktober 2025: kursstruktur, lysbildetekst og innlest lyd for «Likninger». Steg 5–8 ser at resultatene finnes og hopper over dem. Steg 9 og 10 kjøres på nytt med den opprinnelige koden og lager videoen i `output/`. Loggen fra en slik kjøring ligger i [`docs/demo-logg.txt`](docs/demo-logg.txt).

Med `OPENAI_API_KEY` og `ELEVENLABS_API_KEY` i `.env` (se [`.env.example`](.env.example)) kan alle stegene kjøres for et nytt emne.

## 2. RAG og kvalitetssikring

AI-generert undervisning må stemme med pensum og dekke læreplanen. Pipelinen sjekket dette på to måter:

- **RAG** ([`rag/rag_context.py`](rag/rag_context.py)). Kildeteksten deles i biter på 800 tegn med 150 tegns overlapp. Hver bit får en embedding (Gemini). Før et kapittel skrives, hentes bare de bitene som ligner mest på kapittelets tema. Modellen skriver da ut fra riktig stoff, og resten av kildeteksten sendes aldri ut av maskinen.
- **Sjekk mot kompetansemålene** ([`rag/kompetansemaal_validator.py`](rag/kompetansemaal_validator.py)). Hvert kompetansemål for Matematikk 1P har nøkkelord. Etter at lysbildene er generert, måles dekningen. Er den under målet, sendes lysbildene tilbake til modellen med beskjed om å vise inn det som mangler («pass 2»).

```bash
python -m rag.demo
```

```
───────────────── 2 · Hent kontekst for ett kapittel ─────────────────
Spørring: Likninger variabel balanse løse likning formel
│ 0.50 │ kap1 │ # Likninger En likning er en påstand om at to uttrykk er like …
│ 0.42 │ kap1 │ · 2 + 3 = 7. Det stemmer. En vanlig feil er å bare endre den …
Sendt til modellen: 1109 av 2205 tegn. Resten av kildeteksten forlater ikke maskinen.
──────────────── 3 · Kvalitetssjekk mot kompetansemål ────────────────
Lysbildesett: likninger_2025-11-29.json (14 lysbilder)
│ km4 │ Identifisere variable størrelser …  │ utforsking, generalisering, mønster │
│ km5 │ Tolke og bruke formler …            │ formel                              │
Dekning: 67% (mål: 80%)
```

Kvalitetssjekken kjøres på et ekte lysbildesett fra november 2025. I produksjon ble RAG brukt på lærebøker, som ikke kan deles. Demoen bruker derfor en kort tekst som er skrevet for anledningen ([`examples/rag_kilde/`](examples/rag_kilde/)). Uten Gemini-nøkkel brukes en enkel lokal erstatning for embeddings, så demoen kan kjøres uten nett.

## Potensialet

- **Kostnad og tid.** Én ettermiddag ga en time med ferdige videoer for et helt fag. Med lærer, opptak og redigering tar det samme vanligvis langt lengre tid.
- **Skalering.** Pipelinen er bygget rundt læreplankoder. Et nytt fag krever en pedagogisk profil og en kurskonfigurasjon, ikke ny kode.
- **Kvalitet som kan måles.** Dekning av kompetansemålene blir et tall som kan følges over tid og brukes til å forbedre innholdet automatisk.
- **Lisensiert stoff.** Med RAG kan forlagsinnhold brukes som grunnlag uten at hele boka sendes til en språkmodell.

Videogenereringen ble tatt ut av hovedpipelinen i november 2025, og produktet gikk videre med tekst, quiz og repetisjonskort i appen.

## Om koden

- Skrevet av meg, med AI-assistanse i Cursor. Videopipelinen er fra 2.–12. oktober 2025. Sjekken mot kompetansemålene er fra 29. november 2025, og RAG-modulen er fra 24. mars 2026.
- Videopipelinen er tredje generasjon:
  - Juli 2025: min første prototype i TypeScript, med norsk tale og lysbilder gjort om til video.
  - August 2025: en stegbasert versjon i Python, i hovedsak skrevet av en medutvikler.
  - Oktober 2025: versjon 2.0, som er koden her. Den har samme arkitektur og stegrekkefølge som versjonen fra august, men er skrevet på nytt som en pakke med CLI, orchestrator, kursoppsett og pedagogiske profiler. Datamodellen for lysbilder og markdown-eksporten i `slide_generator.py` er hentet fra august-versjonen.
- Hentet fra et privat repo og ryddet for publisering. Hele historikken er ikke med. Endringer fra originalen:
  - API-klienter opprettes først når de trengs, slik at lagrede steg kan kjøres uten nøkler.
  - Ubrukte generatorer og kommandoer er fjernet.
  - Output-mappen kan velges.
  - RAG-modulen har fått en lokal reserve for embeddings og en funksjon som returnerer treff med likhetstall.
- Lysbildeteksten for «Likninger» i `examples/` er gjenskapt fra HTML-filene som ble lagret 12. oktober 2025, fordi `slides.json` senere ble overskrevet. Manuset fra oktober finnes bare som lyd.
- Ikke med: lærebokstoff, eksamensoppgaver, NDLA-artikler, nøkler og interne data.
- Lysbildene og kursstrukturen i `examples/` ble generert med fagartikler fra [NDLA](https://ndla.no) som grunnlag. Kompetansemålene er hentet fra Utdanningsdirektoratets læreplan for Matematikk 1P.

## Lisens

Koden er lisensiert under [MIT](LICENSE). Eksempelfilene i `examples/` og `docs/` (lysbilder, lyd og video) er generert av pipelinen og følger med for å vise hvordan den fungerte. De omfattes ikke av MIT-lisensen.
