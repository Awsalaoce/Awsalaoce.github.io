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
└── requirements.txt
```

## Starta på din dator (Windows)

```
cd lbt-app
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Öppna sedan http://127.0.0.1:8000 i webbläsaren. Databasen `lbt.db` skapas automatiskt.

## AI (valfritt)

Utan API-nyckel fungerar allt utom att läsa skylten från foto (då skriver man in den själv).
Skaffa en nyckel på console.anthropic.com och sätt den innan du startar:

```
set ANTHROPIC_API_KEY=din-nyckel
```

Varje foto kostar en liten summa per anrop. Kolla priset på anthropic.com innan du sätter igång.

## Funktioner

- Översikt för väntande, pågående och klara bilar
- Registrering med regnummer, tjänster, anteckningar och kundtelefon
- Automatisk läsning av registreringsskylt när Claude API är konfigurerat
- Separata flöden för klar och betald
- Sökbar historik och dagsöversikt
- Hantering av tjänster och individuella priser
- Responsivt mörkt gränssnitt för mobil och dator

## Publicera på Render

Projektets `render.yaml` innehåller en färdig konfiguration. Efter att projektmappen
har pushats till GitHub väljer du i Render **New > Blueprint** och anger samma
GitHub-repository. Render kör sedan:

```text
cd lbt-app && pip install -r requirements.txt
cd lbt-app && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

SQLite-databasen sparas lokalt på tjänsten. För permanent lagring i produktion bör
tjänsten kopplas till en extern databas eller ett persistent diskmount.

## Nästa steg

- Inloggning för ägare och arbetare
- SMS till kunden när bilen är klar (kund_telefon finns redan i databasen)
- Lägga ut appen på nätet (t.ex. Render, Railway eller Fly.io) så att den nås från mobilen
