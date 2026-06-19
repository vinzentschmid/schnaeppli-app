# Agent ↔ App: so hängen sie zusammen

Der **SchnäppleJäger-Agent** (geplanter Task in Cowork) und die **App** (Docker)
tauschen über den gemeinsamen Ordner `data/` aus. Kein Netzwerk nötig – der Agent
hat Dateizugriff auf den Projektordner, die App mountet denselben Ordner.

```
data/
  inbox/        <-  Agent legt neue Funde als JSON ab   ->  App importiert sie in die DB
  inbox/processed/   (App verschiebt verarbeitete Dateien hierher)
  exports/
    profile.json <-  App schreibt die aktuelle Konfiguration  -> Agent liest Geschmack + Ort
    ratings.json <-  App schreibt alle Bewertungen            -> Agent lernt (mag/mag nicht)
```

## Was der Agent beim Lauf tun soll

1. **Konfiguration lesen:** `data/exports/profile.json` → Ort, Stile, Materialien,
   Farben, Lieblings-Designer, Mindest-Ersparnis, Bewertungs-Schwelle. Danach suchen.
2. **Bewertungen lesen:** `data/exports/ratings.json` → Funde, die mit ≥ Schwelle bewertet
   wurden (= „gefällt"), als Vorbild nehmen; < Schwelle (= „gefällt nicht") meiden.
3. **Neue Funde schreiben:** pro Lauf eine Datei `data/inbox/funde-YYYY-MM-DD.json`
   (ein Array von Fund-Objekten, Format siehe `sample_find.json`). Die App importiert
   sie automatisch (Poller alle 60 s + beim Start) und dedupliziert über den Link.
4. **Aufräumen:** verkaufte/tote Inserate muss der Agent NICHT mehr aus HTML löschen –
   das macht der Nutzer per „Verkauft/entfernen" in der App, oder der Agent setzt den
   Status per `POST /api/finds/{id}/status {"status":"sold"}` (falls die App über
   `http://localhost:8000` erreichbar ist).

## Pflichtfelder pro Fund
`title` und `link`. Alles andere ist optional, aber `image_url`, `price`,
`market_price`, `savings_pct`, `score`, `reason`, `location`, `designer` machen den
Bericht erst nützlich. Die `external_id` wird automatisch aus dem Link abgeleitet
(letzte lange Zahl), kann aber auch explizit gesetzt werden.

## REST-Alternative (wenn erreichbar)
- `POST /api/finds` mit einem Fund-Objekt
- `POST /api/import` (Inbox sofort importieren)
- `GET /api/config` / `GET /api/finds`
