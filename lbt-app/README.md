# LBT Bilservice – egen app i Python

Samma app som i AppSheet, men byggd från grunden: FastAPI (webbserver), SQLModel + SQLite (databas), Jinja2 (HTML-sidor) och Claude-API:t för AI.

## Mappar

```
lbt-app/
├── app/
│   ├── models.py      # Databasen: Tjanst, Besok, BesokTjanst
│   ├── main.py        # Alla sidor och knappar (routes)
│   ├── ai.py          # AI: läs regnummer från foto + dagens sammanfattning
│   ├── templates/     # HTML för varje skärm
│   └── static/style.css
├── tests/             # Tester av inloggning och besöksuppgifter
└── requirements.txt
```

## Starta på din dator (Windows)

```
cd lbt-app
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Öppna sedan http://127.0.0.1:8000 i webbläsaren. Databasen `lbt.db` skapas automatiskt.
För lokal inloggning kan du sätta `LBT_APP_PASSWORD`; användarnamnet är `owner`
om `LBT_APP_USER` inte anges.

## AI (valfritt)

Utan API-nyckel fungerar allt utom att läsa skylten från foto (då skriver man in den själv).
Skaffa en nyckel på console.anthropic.com och sätt den innan du startar:

```powershell
$env:ANTHROPIC_API_KEY = "din-nyckel"
```

Varje foto kostar en liten summa per anrop. Kolla priset på anthropic.com innan du sätter igång.

## Funktioner

- Översikt för väntande, pågående och klara bilar
- Registrering med regnummer, tjänster, anteckningar och kundtelefon
- Automatisk läsning av registreringsskylt när Claude API är konfigurerat
- Separata flöden för klar och betald
- Redigering av kundtelefon och anteckningar på ett besök
- Sökbar historik och dagsöversikt
- Hantering av tjänster och individuella priser
- HTTP Basic-inloggning i produktion
- PostgreSQL-stöd med SQLite för lokal utveckling
- Responsivt mörkt gränssnitt för mobil och dator

Kör testerna med `python -m unittest discover -s tests -v` från `lbt-app`.

## Publicera på Render

Projektets `render.yaml` innehåller en färdig konfiguration. Efter att projektmappen
har pushats till GitHub väljer du i Render **New > Blueprint** och anger samma
GitHub-repository. Ange ett starkt `LBT_APP_PASSWORD` och `DATABASE_URL` när
Blueprint ber om det. `DATABASE_URL` ska vara databasens interna PostgreSQL-URL.
Inloggningen använder HTTP Basic Auth; användarnamnet är `owner` som standard och
kan ändras med `LBT_APP_USER`.

Render kör sedan:

```text
cd lbt-app && pip install -r requirements.txt
cd lbt-app && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Appen vägrar starta på Render om lösenord eller PostgreSQL-URL saknas. SQLite
används endast lokalt; Render Free har inte beständig lokal disk. Koppla därför
en PostgreSQL-databas innan appen används med produktionsdata.
