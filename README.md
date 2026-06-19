# 🪑 SchnäppleJäger

Eine selbstgehostete Web-App, die täglich Vintage-/Designermöbel-Schnäppchen sammelt,
sie als Bericht anzeigt und aus deinen 1–10-Bewertungen deinen Geschmack lernt.
Läuft komplett lokal über Docker (Web-App + PostgreSQL).

> Aus dem persönlichen „SchnäppleJäger"-Agenten für Westösterreich entstanden – jetzt
> über die Konfigurationsseite für **jeden Ort und jeden Geschmack** nutzbar.

## Features
- **Bericht** mit Foto, Preis vs. geschätztem Marktpreis, Ersparnis %, Designer/Marke,
  Stil-Passung und Schnäppchen-Score.
- **Bewertung 1–10** pro Fund. Alles **unter deiner Schwelle (Standard 7)** verschwindet
  automatisch aus dem Bericht und zählt als „gefällt nicht".
- **Lernen:** jede Bewertung wird als Lernsignal (`ratings.json`) für den Such-Agenten exportiert.
- **Konfiguration** direkt in der Seite: Ort/Umkreis, Stile, Materialien, Farben,
  Lieblings-Designer, Mindest-Ersparnis, Schwelle.
- **„Verkauft / entfernen"**-Knopf pro Fund – tote Inserate raus.
- **PostgreSQL** als Datenbank, alles in Docker-Containern.

## Schnellstart
Voraussetzung: Docker Desktop.

```bash
cd schnaeppli-app
cp .env.example .env          # optional anpassen
docker compose up --build
```

Dann im Browser öffnen: **http://localhost:8000**

Beim ersten Start werden die Demo-Funde aus `data/inbox/` importiert und eine
Standard-Konfiguration angelegt. Über ⚙️ **Geschmack & Ort** alles anpassen.

## Architektur
```
Browser ──HTTP──> web (FastAPI, Port 8000) ──SQL──> db (PostgreSQL)
                        │
                        └── liest/schreibt ./data  (geteilt mit dem Such-Agenten)
```
- `web` – FastAPI: REST-API + statische Bericht-Seite. Importiert neue Funde aus
  `data/inbox/` (beim Start + alle 60 s).
- `db` – PostgreSQL 16, Daten in einem benannten Docker-Volume (`db_data`).
- `data/` – gemeinsamer Ordner mit dem Agenten (siehe `agent/AGENT_INTEGRATION.md`).

## Wie kommen neue Funde rein?
Der **SchnäppleJäger-Agent** (separater geplanter Task in Cowork) legt pro Lauf eine
JSON-Datei in `data/inbox/` ab. Format: `agent/sample_find.json`. Die App importiert
automatisch und dedupliziert über den Inserat-Link. Details: `agent/AGENT_INTEGRATION.md`.

Manuell testen geht auch:
```bash
curl -X POST http://localhost:8000/api/finds \
  -H "Content-Type: application/json" \
  -d @agent/sample_find.json
```

## API (Kurzüberblick)
| Methode | Pfad | Zweck |
|--------|------|------|
| GET | `/api/finds?include_hidden=` | Funde (sichtbar / inkl. ausgeblendet) |
| POST | `/api/finds` | Fund anlegen/aktualisieren |
| POST | `/api/finds/{id}/rating` | Bewertung 1–10 setzen |
| POST | `/api/finds/{id}/status` | Status (`active`/`sold`/`removed`/`hidden`) |
| GET/PUT | `/api/config` | Geschmack & Ort lesen/speichern |
| POST | `/api/import` | Inbox sofort importieren |
| GET | `/api/health` | Healthcheck |

## Ohne Docker (Entwicklung)
```bash
cd backend
pip install -r requirements.txt
# Fällt ohne DATABASE_URL auf eine lokale SQLite-Datei zurück:
uvicorn app.main:app --reload
```

## Konfiguration (.env)
| Variable | Standard | Bedeutung |
|---------|----------|-----------|
| `POSTGRES_USER/PASSWORD/DB` | schnaeppli | DB-Zugang |
| `RATING_THRESHOLD` | 7 | Default-Schwelle (überschreibbar in der App-Konfig) |

## Lizenz
Privates Projekt – frei nutzbar.
