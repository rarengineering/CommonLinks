# CommonLinks

When working with this codebase, prioritize readability over cleverness. Ask clarifying questions before making architectural changes.

## Über das Projekt

Interne Webapp (nur im Firmennetz erreichbar, Zugriff per Firewall-Regel eingeschränkt), die ein Dashboard mit Links darstellt.

- Links werden als **Cards** dargestellt, umschaltbar zwischen **Board-** und **Listen-Layout**.
- **Lesen** ist ohne Anmeldung möglich.
- **Erstellen, Anpassen, Löschen** erfordert eine Anmeldung als Admin.
- Jede Card zeigt einen **Erreichbarkeits-Status**, der im Browser geprüft wird (siehe unten).

## Tech-Stack

| Bereich | Technologie |
|---|---|
| Backend | Python ≥ 3.12, **FastAPI**, Pydantic v2, uvicorn |
| Datenbank | **SQLite** via **SQLModel** – nur für Benutzer/Anmeldung |
| Auth | `bcrypt` (Passwort-Hashing), **PyJWT** (HS256) |
| Paketverwaltung | **uv** (Backend), **npm** (Frontend) |
| Frontend | **Vue 3** + **Vite** + **TypeScript**, Pinia (State), Vue Router |
| Styling | Eigenes CSS mit CSS-Variablen (Scoped Styles), kein UI-Framework |
| Tests | **pytest** (Backend), **Vitest** (Frontend-Unit), **Playwright** (E2E/Regression) |
| Code-Qualität | ruff (Lint + Format), mypy `--strict`, ESLint + Prettier, vue-tsc |
| Betrieb | Ubuntu Server 26.04 LTS, **nginx** als Reverse Proxy, uvicorn als **systemd**-Service |

## Architektur

```
Browser ──HTTPS──> nginx ─┬─ /            → frontend/dist (SPA, statisch)
                          └─ /api/        → uvicorn 127.0.0.1:8000 (FastAPI)
```

- Alles läuft über **eine Origin** → kein CORS nötig. In der Entwicklung übernimmt der Vite-Proxy die Rolle von nginx.
- API ist versioniert: alle Endpunkte unter `/api/v1/`. OpenAPI-Doku unter `/api/docs`.
- Logos liefert das Backend aus (`/api/v1/logos/…`), damit die Sicherheits-Header an einer Stelle gesetzt werden.
- Das Backend wird über eine App-Factory gestartet: `uvicorn backend.main:create_app --factory`.
- **Genau ein uvicorn-Worker**: Der Schreib-Lock für `links.json` gilt nur innerhalb eines Prozesses.

### Datenhaltung

| Was | Wo (Produktion) | Wo (Entwicklung) |
|---|---|---|
| Benutzer | `/srv/commonlinks/commonlinks.db` (SQLite) | `data/commonlinks.db` |
| Links (Cards) | `/srv/commonlinks/links.json` | `data/links.json` |
| Logos | `/srv/commonlinks/logos/` | `data/logos/` |

Pfade kommen aus `.env` (`DATA_DIR`), nie hartcodiert.

**Card-Schema** (`links.json` enthält eine Liste davon):

```json
{
  "id": "uuid4",
  "title": "string, 1–100 Zeichen",
  "url": "http(s)://…",
  "description": "string, optional, max. 300 Zeichen",
  "category": "string, optional",
  "logo": "dateiname.png | dateiname.svg | null",
  "position": 0,
  "updated_at": "ISO-8601"
}
```

Regeln für den JSON-Speicher:
- **Atomar schreiben**: in temporäre Datei im selben Verzeichnis schreiben, dann `os.replace()`.
- Schreibzugriffe mit einem Lock serialisieren (ein Prozess, ein `threading.Lock`/`asyncio.Lock`).
- Beim Lesen mit Pydantic validieren; ungültige Datei → Fehler loggen, nicht überschreiben.

### API-Endpunkte (v1)

| Methode | Pfad | Auth |
|---|---|---|
| `GET` | `/api/v1/links` | – |
| `POST` | `/api/v1/links` | Admin |
| `PUT` | `/api/v1/links/{id}` | Admin |
| `DELETE` | `/api/v1/links/{id}` | Admin |
| `POST` | `/api/v1/links/{id}/logo` | Admin (Multipart-Upload) |
| `DELETE` | `/api/v1/links/{id}/logo` | Admin |
| `GET` | `/api/v1/logos/{filename}` | – |
| `POST` | `/api/v1/auth/login` | – |
| `POST` | `/api/v1/auth/logout` | – (löscht nur das Cookie) |
| `GET` | `/api/v1/auth/me` | Admin |
| `GET` | `/api/v1/health` | – |

## Sicherheit

Die Seite ist intern, trotzdem gilt: **Firewall ersetzt kein HTTPS und keine Eingabevalidierung.**

- **HTTPS** mit Zertifikat der internen CA (Let's Encrypt nicht möglich, Server hat kein Internet).
- **Passwörter**: `bcrypt`, Cost-Faktor 12. Klartext-Passwörter nie loggen.
- **JWT**: im Cookie `access_token` mit `HttpOnly; Secure; SameSite=Strict; Path=/api`. **Nicht** im `localStorage`. Gültigkeit 8 h, kein Refresh-Token – danach neu anmelden. Secret aus `.env` (`JWT_SECRET`, mind. 32 Byte zufällig).
- **Login-Schutz**: Rate-Limit in nginx (`limit_req`, z. B. 5 Anfragen/Minute pro IP auf `/api/v1/auth/login`). Fehlermeldung unterscheidet nicht zwischen „Benutzer unbekannt“ und „Passwort falsch“.
- **Logo-Upload**:
  - Nur `.png` und `.svg`, max. 512 KB, Typ anhand des Inhalts prüfen (nicht nur Endung).
  - Dateiname wird serverseitig vergeben (`{link_id}.{ext}`) → kein Path Traversal.
  - SVG mit `defusedxml` parsen; ablehnen bei `<script>`, `<foreignObject>`, `on*`-Attributen, `javascript:`- oder externen `href`s.
  - Das Backend liefert Logos mit `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'` und `X-Content-Type-Options: nosniff` aus.
  - Im Frontend Logos nur per `<img>` einbinden, nie inline.
- **URL-Validierung**: nur `http://` und `https://` erlaubt (kein `javascript:`, `data:`, `file:`).
- **Audit-Log**: Jede Änderung (create/update/delete/login) wird mit Benutzername und Zeitstempel geloggt (stdout → journald).

## Link-Status (clientseitig)

Der Server hat keinen Internetzugang, darum prüft der **Browser** die Erreichbarkeit.

Technische Grenze: Wegen CORS kann der Browser den HTTP-Statuscode fremder Seiten **nicht** lesen. Ein 404 ist daher nicht erkennbar. Es gibt nur diese Zustände:

| Status | Bedeutung | Ermittlung |
|---|---|---|
| `checking` | Prüfung läuft | – |
| `online` | Server antwortet | `fetch(url, { mode: 'no-cors', method: 'HEAD' })` resolved |
| `offline` | Keine Antwort / Timeout | `fetch` rejected oder Timeout (5 s, `AbortController`) |
| `unknown` | Nicht prüfbar | z. B. `http://`-Link auf HTTPS-Seite (Mixed Content) |

- Max. 6 parallele Prüfungen.
- Ergebnis pro URL 5 Minuten in `sessionStorage` cachen.
- Manuell neu prüfbar (Button).

## Verzeichnisstruktur

Die Ordnerstruktur ist vorgegeben und wird beibehalten (`models/` liegt im Root, nicht unter `backend/`).

```
CLAUDE.md
pyproject.toml          # Backend-Abhängigkeiten, ruff/mypy/pytest-Konfiguration
uv.lock                 # gepinnte Versionen (committen)
.env.example            # Vorlage; echte .env nie committen
backend/
  main.py               # create_app(): App-Factory, Router, Exception-Handler
  cli.py                # python -m backend.cli create-admin
  api/
    deps.py             # Dependencies: Settings, DB-Session, Stores, get_current_admin
    v1/                 # Route Handler: auth.py, links.py, logos.py, health.py
  core/
    config.py           # Settings (pydantic-settings, liest .env)
    security.py         # bcrypt, JWT
    database.py         # SQLite-Engine, Tabellen anlegen
    link_store.py       # links.json: atomar schreiben, Lock
    logo_storage.py     # PNG/SVG-Prüfung, Ablage der Logos
models/
  user.py               # User (SQLModel-Tabelle), LoginRequest, UserRead
  link.py               # Link, LinkCreate, LinkUpdate (Pydantic)
tests/                  # pytest, Fixtures in tests/conftest.py
frontend/
  src/
    api/                # fetch-Wrapper (client.ts) + Endpunkt-Funktionen
    components/         # LinkCard, LinkFormDialog, StatusBadge, AppHeader (+ *.spec.ts)
    composables/        # useLinkStatus (+ *.spec.ts)
    stores/             # Pinia: auth, links
    views/              # DashboardView (inkl. Admin-Aktionen), LoginView
    router/
  e2e/                  # Playwright-Tests; start-backend.mjs startet ein Test-Backend
deploy/
  build_release.py      # Offline-Release bauen (auf Rechner mit Internet)
  install.sh            # Installation/Update auf dem Server, inkl. Auto-Rollback
  commonlinks-cli       # → /usr/local/bin: Admin-CLI mit Produktionskonfiguration
  backup.sh             # → /usr/local/sbin/commonlinks-backup
  commonlinks.env.example  # Vorlage für /etc/commonlinks/commonlinks.env
  nginx/                # Site-Vorlage (__SERVER_NAME__) + Proxy-Snippet
  systemd/              # commonlinks.service, commonlinks-backup.{service,timer}
docs/
  installation.md       # Betriebshandbuch: Installation, Update, Rollback, Backup, Fehlerbehebung
data/                   # Nur lokal für Entwicklung (gitignored)
build/, dist/           # Release-Build (gitignored)
```

Unit-Tests im Frontend liegen neben der getesteten Datei (`LinkCard.spec.ts` neben `LinkCard.vue`).

## Standards

- **Type Hints** auf allen Python-Funktionen; mypy `--strict` muss sauber durchlaufen.
- **TypeScript** im Frontend, `strict: true`, kein `any` ohne Begründung.
- Code, Bezeichner und Kommentare auf **Englisch**; UI-Texte auf **Deutsch**.
- **Tests**:
  - Jeder API-Endpunkt hat pytest-Tests (Erfolg, Validierungsfehler, fehlende Berechtigung).
  - Fixtures in `tests/conftest.py`; Tests nutzen ein temporäres `DATA_DIR` (`tmp_path`), nie echte Daten.
  - Regressionstests: Playwright-E2E für die Hauptabläufe (Dashboard anzeigen, Layout wechseln, Login, Link anlegen/ändern/löschen, Logo hochladen).
  - Gefundene Bugs bekommen zuerst einen Test, der den Bug reproduziert.
- **Git**: kleine, thematische Commits; `main` bleibt lauffähig. `.env`, `data/` und Build-Artefakte nie committen.
- **API-Versionierung**: Breaking Changes nur in neuer Version (`/api/v2/`), alte Version bleibt bis zur Migration bestehen.

## Common Commands

```bash
# Erstes Setup
cp .env.example .env                            # dann JWT_SECRET setzen, COOKIE_SECURE=false lokal
uv sync                                         # Python-Abhängigkeiten → .venv
uv run python -m backend.cli create-admin --username admin
npm --prefix frontend install
npm --prefix frontend exec playwright install chromium   # einmalig, für E2E

# Backend
uv run uvicorn backend.main:create_app --factory --reload   # http://127.0.0.1:8000, Doku /api/docs
uv run pytest                                   # Tests
uv run ruff check . && uv run ruff format .     # Lint + Format
uv run mypy                                     # Typprüfung (strict)

# Frontend
npm --prefix frontend run dev                   # http://localhost:5173, proxyt /api → :8000
npm --prefix frontend run test                  # Vitest
npm --prefix frontend run test:e2e              # Playwright (startet Backend + Frontend selbst)
npm --prefix frontend run lint                  # ESLint + Prettier-Check
npm --prefix frontend run typecheck             # vue-tsc
npm --prefix frontend run build                 # → frontend/dist

# Release für den Server
uv run python deploy/build_release.py --python-version 3.14   # → dist/commonlinks-<version>.tar.gz
```

## Deployment (offline)

Vollständige Anleitung für den Betrieb: **[docs/installation.md](docs/installation.md)**. Diese Datei bei Änderungen an `deploy/` immer mitpflegen.

Kurzfassung:
1. Auf einem Rechner **mit** Internet: `uv run python deploy/build_release.py --python-version <python3 des Servers>`. Baut das Frontend in einer Kopie unter `build/` (der Dev-Server darf laufen), löst die Python-Pakete aus `uv.lock` für Linux x86_64 auf und lädt sie als Wheels mit SHA-256-Hashes. Ergebnis: `dist/commonlinks-<version>.tar.gz` + `.sha256`.
2. Archiv auf den Server kopieren, prüfen, entpacken.
3. Erstinstallation: `sudo ./deploy/install.sh --server-name <host>`. Update: `sudo ./deploy/install.sh`.

Server-Layout:

| Pfad | Zweck |
|---|---|
| `/opt/commonlinks/releases/<version>/` | Release inkl. eigenem `venv/`; die letzten 3 bleiben erhalten |
| `/opt/commonlinks/current` | Symlink auf das aktive Release (Update/Rollback = umschalten) |
| `/srv/commonlinks/` | Daten (`commonlinks:commonlinks`, 0750) |
| `/etc/commonlinks/commonlinks.env` | Produktionskonfiguration (`root:commonlinks`, 0640), wird bei Updates nie überschrieben |
| `/etc/nginx/sites-available/commonlinks.conf` | Nur bei Erstinstallation angelegt, danach Eigentum des Betriebs |

Wichtige Eigenschaften, die bei Änderungen erhalten bleiben müssen:
- **Offline**: `install.sh` braucht weder Internet noch `python3-venv` (`venv --without-pip`, pip läuft direkt aus seinem Wheel).
- **Auto-Rollback**: Antwortet das neue Release nicht innerhalb von 30 s auf `/api/v1/health`, schaltet `install.sh` auf das vorherige zurück.
- **Python-Version**: Das Release ist an eine Minor-Version gebunden (`RELEASE`-Datei); `install.sh` bricht bei Abweichung ab.
- **Zeilenenden**: Dateien in `deploy/` sind LF (`.gitattributes`); `build_release.py` normalisiert zusätzlich.
- **nginx**: Kein `add_header` in `location`-Blöcken (verwirft sonst die Security-Header). CSP `connect-src` muss `http: https:` erlauben (Link-Status-Prüfung im Browser).
- **API-Doku** ist in Produktion aus (`API_DOCS=false`), da Swagger UI ein CDN braucht.

Admin-Verwaltung auf dem Server: `sudo commonlinks-cli create-admin|set-password|list-admins|delete-admin`.
Backup: täglich per `commonlinks-backup.timer` nach `/var/backups/commonlinks` (30 Tage).

Getestet (09.12.2026) in einem Offline-Container `ubuntu:26.04` (Python 3.14.4, nginx 1.28.3, ohne `python3-venv`): Erstinstallation, HTTPS-Funktionstest, Update, Auto-Rollback, Backup/Restore, CLI. systemd selbst lief dort nicht als PID 1 (Docker Desktop nutzt cgroup v1); die Units wurden mit `systemd-analyze verify` geprüft, Härtung `systemd-analyze security`: 3.0 „OK“. Shell-Skripte: ShellCheck ohne Befund.

## Notes

Getroffene Annahmen – bei Bedarf anpassen:
- Lesen ohne Login, da die Seite nur intern erreichbar ist.
- Eine Rolle (Admin); mehrere Admins möglich, Anlage nur per CLI (keine Benutzerverwaltung in der UI).
- Cards bleiben als JSON gespeichert (bewusste Entscheidung), SQLite nur für Benutzer.
- Felder `description`, `category`, `position` sind optional. `position` ist im Backend vorhanden, die UI bietet noch kein Umsortieren.
- Admin-Aktionen (Neu, Bearbeiten, Löschen) erscheinen direkt im Dashboard, wenn man angemeldet ist; es gibt keine separate Admin-Seite.
- Keine DB-Migrationen (Alembic) – die User-Tabelle wird beim Start angelegt. Bei Schemaänderungen nachrüsten.

Noch offen:
- Erste Installation auf dem echten Server: dabei besonders den Start unter echtem systemd (Härtung) beobachten, siehe Test-Hinweis oben.
- npm audit meldet moderate Lücken in Dev-Abhängigkeiten (`@vue/test-utils` → `js-beautify` → `glob`/`minimatch`). Nicht im ausgelieferten Code; beobachten, Update abwarten.
