# CommonLinks

Ein schlankes Link-Dashboard für das Firmennetz: Wichtige interne und externe Seiten als Cards an einem Ort, mit Live-Anzeige, ob sie erreichbar sind.

> [!NOTE]
> **Hinweis zur Entstehung:** Dieses Projekt wurde zum grössten Teil mit KI-Unterstützung (Claude Code von Anthropic) erstellt: Code, Tests, Deployment-Skripte und Dokumentation. Die Anforderungen, die Architekturentscheidungen und die Prüfung der Ergebnisse stammen von einem Menschen. Trotzdem gilt: Bitte den Code vor dem produktiven Einsatz selbst prüfen. Die Software wird ohne Gewähr bereitgestellt.

## Funktionen

- **Cards** mit Titel, URL, Beschreibung, Kategorie und Logo, umschaltbar zwischen **Board-** und **Listenansicht**
- **Lesen ohne Anmeldung**; Anlegen, Bearbeiten und Löschen nur für Admins
- **Erreichbarkeits-Status** pro Link, geprüft im Browser (`online`, `offline`, `unknown`)
- **Logo-Upload** (PNG/SVG) mit serverseitiger Inhaltsprüfung
- **Offline-Installation** auf Ubuntu-Servern ohne Internetzugang, inklusive Auto-Rollback bei Updates

## Tech-Stack

| Bereich | Technologie |
|---|---|
| Backend | Python ≥ 3.12, FastAPI, Pydantic v2, SQLModel (SQLite) |
| Frontend | Vue 3, Vite, TypeScript, Pinia |
| Tests | pytest, Vitest, Playwright |
| Betrieb | nginx (Reverse Proxy, HTTPS), uvicorn als systemd-Service |

Links werden in einer JSON-Datei gespeichert, SQLite nur für die Admin-Benutzer.

## Schnellstart (Entwicklung)

Voraussetzungen: [uv](https://docs.astral.sh/uv/), Node.js mit npm.

```bash
cp .env.example .env          # JWT_SECRET setzen, lokal COOKIE_SECURE=false
uv sync
uv run python -m backend.cli create-admin --username admin
npm --prefix frontend install

# In zwei Terminals:
uv run uvicorn backend.main:create_app --factory --reload   # API auf :8000
npm --prefix frontend run dev                               # http://localhost:5173
```

Die API-Dokumentation ist lokal unter `http://127.0.0.1:8000/api/docs` erreichbar.

## Tests und Code-Qualität

```bash
uv run pytest                       # Backend
uv run ruff check . && uv run mypy  # Lint + Typprüfung
npm --prefix frontend run test      # Frontend-Unit-Tests
npm --prefix frontend run test:e2e  # End-to-End (Playwright)
```

## Deployment

Das Release wird auf einem Rechner mit Internet gebaut und auf dem Server offline installiert:

```bash
uv run python deploy/build_release.py --python-version 3.14
# Archiv aus dist/ auf den Server kopieren, entpacken, dann:
sudo ./deploy/install.sh --server-name <host>
```

Details zu Installation, Update, Rollback und Backup: **[docs/installation.md](docs/installation.md)**.

## Sicherheit in Kürze

- Anmeldung per JWT in einem `HttpOnly`-Cookie, Passwörter mit bcrypt
- Nur `http(s)://`-URLs erlaubt, SVG-Logos werden auf Skripte und externe Verweise geprüft
- Gedacht für den Betrieb **hinter einer Firewall im internen Netz**, nicht für das offene Internet

## Einschränkungen

- Wegen CORS kann der Browser keine HTTP-Statuscodes fremder Seiten lesen: Eine Seite, die mit 404 antwortet, gilt als `online`.
- Es gibt nur eine Rolle (Admin). Admins werden per CLI angelegt, nicht in der Oberfläche.
- Das Backend muss mit genau einem uvicorn-Worker laufen.

## Lizenz

[MIT](LICENSE): Der Code darf frei verwendet, angepasst und weitergegeben werden. Bedingung: Der Copyright-Hinweis mit dem Link auf dieses Repository und der Lizenztext bleiben in allen Kopien und abgeleiteten Werken erhalten.
