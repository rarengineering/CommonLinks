# CommonLinks – Installation und Betrieb

Diese Anleitung beschreibt, wie CommonLinks auf einem **Ubuntu Server 26.04 LTS ohne Internetzugang** installiert, aktualisiert, gesichert und betrieben wird.

Zielgruppe: Administratorinnen und Administratoren des Servers. Kenntnisse in Linux-Grundlagen (sudo, systemd, nginx) werden vorausgesetzt; Python- oder Node.js-Kenntnisse sind nicht nötig.

## Inhalt

1. [Überblick](#1-überblick)
2. [Voraussetzungen](#2-voraussetzungen)
3. [Release bauen (Entwicklungsrechner)](#3-release-bauen-entwicklungsrechner)
4. [Release auf den Server übertragen](#4-release-auf-den-server-übertragen)
5. [TLS-Zertifikat einrichten](#5-tls-zertifikat-einrichten)
6. [Erstinstallation](#6-erstinstallation)
7. [Update](#7-update)
8. [Rollback](#8-rollback)
9. [Betrieb: Dienst, Logs, Überwachung](#9-betrieb-dienst-logs-überwachung)
10. [Admin-Benutzer verwalten](#10-admin-benutzer-verwalten)
11. [Konfiguration](#11-konfiguration)
12. [Backup und Restore](#12-backup-und-restore)
13. [Sicherheit](#13-sicherheit)
14. [Fehlerbehebung](#14-fehlerbehebung)
15. [Deinstallation](#15-deinstallation)
16. [Referenz: Dateien und Verzeichnisse](#16-referenz-dateien-und-verzeichnisse)

---

## 1. Überblick

```
Browser ──HTTPS :443──> nginx ─┬─ /       → /opt/commonlinks/current/frontend/dist  (statische Dateien)
                               └─ /api/   → 127.0.0.1:8000  uvicorn/FastAPI  (systemd: commonlinks)
                                                 │
                                                 └─ /srv/commonlinks  (Daten)
```

| Komponente | Aufgabe |
|---|---|
| **nginx** | Einziger Einstiegspunkt. TLS, Sicherheits-Header, Rate-Limit für den Login, liefert das Frontend aus und leitet `/api/` an das Backend weiter. |
| **commonlinks.service** | Backend (Python/FastAPI), lauscht nur auf `127.0.0.1:8000`. Läuft als Systembenutzer `commonlinks`. |
| **/srv/commonlinks** | Alle Daten: `commonlinks.db` (Admin-Benutzer), `links.json` (Links), `logos/` (hochgeladene Logos). |
| **commonlinks-backup.timer** | Nächtliches Backup nach `/var/backups/commonlinks`. |

**Warum ein Release-Archiv?** Der Server hat keinen Internetzugang und kann weder Python- noch npm-Pakete herunterladen. Deshalb wird auf einem Rechner *mit* Internet ein Archiv gebaut, das alles enthält: das fertig gebaute Frontend, den Backend-Code und alle Python-Pakete für Linux. Auf dem Server wird nur entpackt und installiert.

**Releases und Rollback:** Jede Version wird in ein eigenes Verzeichnis `/opt/commonlinks/releases/<version>` installiert. Der Symlink `/opt/commonlinks/current` zeigt auf die aktive Version. Ein Update ist damit ein Umschalten des Symlinks; ein Rollback ebenso. Die letzten 3 Releases bleiben erhalten.

**Hinweis zum Link-Status:** Die Erreichbarkeit der Links prüft der **Browser** der Benutzer, nicht der Server (der hat kein Internet). Der Server braucht dafür keine Freigaben.

---

## 2. Voraussetzungen

### Server

| Anforderung | Prüfen mit | Hinweis |
|---|---|---|
| Ubuntu Server 26.04 LTS, **x86_64** | `lsb_release -d; uname -m` | Andere Architekturen werden vom Release nicht unterstützt. |
| **Python 3** (Standard-Paket `python3`) | `python3 --version` | Ubuntu 26.04 bringt Python 3.14 mit. Das Release muss für **dieselbe Minor-Version** gebaut sein (siehe Abschnitt 3). |
| **nginx** | `nginx -v` | Über den internen Paket-Mirror oder als `.deb` installieren: `sudo apt install nginx` |
| systemd, `runuser`, `useradd` | – | Auf Ubuntu Server standardmässig vorhanden. |
| Ca. 300 MB freier Platz in `/opt` | `df -h /opt` | Pro Release ca. 60–80 MB, es werden 3 Releases behalten. |

Das Paket `python3-venv` ist **nicht** nötig. Eine Internetverbindung ebenfalls nicht.

### Netzwerk und Firewall

| Port | Richtung | Zweck |
|---|---|---|
| 443/tcp | eingehend aus dem Firmennetz | Dashboard (HTTPS) |
| 80/tcp | eingehend aus dem Firmennetz | Nur Weiterleitung auf HTTPS (optional, aber empfohlen) |
| 8000/tcp | **nicht freigeben** | Backend, nur lokal für nginx erreichbar |

Ausserdem: ein **DNS-Eintrag** für den gewünschten Hostnamen (z. B. `links.firma.intern`), der auf den Server zeigt.

### TLS-Zertifikat

Ein Zertifikat der **internen CA** für den Hostnamen (Abschnitt 5). Let's Encrypt funktioniert ohne Internet nicht.

### Rechner zum Bauen des Releases

Ein Rechner **mit Internetzugang** (Windows oder Linux) mit:

- einem Checkout dieses Repositories
- [uv](https://docs.astral.sh/uv/) (`uv --version`)
- Node.js mit npm (`npm --version`)

---

## 3. Release bauen (Entwicklungsrechner)

1. **Laufende Dev-Server stoppen** (Vite, Playwright). Unter Windows sperren sie Dateien in `frontend/node_modules`, und der Build bricht ab.

2. **Tests ausführen.** Nur ein getesteter Stand wird ausgeliefert:

   ```bash
   uv run pytest
   npm --prefix frontend run test
   npm --prefix frontend run test:e2e
   ```

3. **Python-Version des Servers prüfen** (auf dem Server): `python3 --version` → z. B. `Python 3.14.3` → Minor-Version `3.14`.

4. **Release bauen** (im Repository-Verzeichnis):

   ```bash
   uv run python deploy/build_release.py --python-version 3.14
   ```

   Das Skript
   - installiert die Frontend-Abhängigkeiten exakt nach `package-lock.json` (`npm ci`) und baut das Frontend,
   - ermittelt die Python-Pakete exakt nach `uv.lock`, für Linux und die angegebene Python-Version,
   - lädt alle Pakete als Linux-Wheels herunter, **mit Prüfsummen** (der Server installiert nur Pakete, deren Hash passt),
   - packt alles in ein Archiv.

5. **Ergebnis** in `dist/`:

   ```
   dist/commonlinks-0.1.0-20261209-1830.tar.gz
   dist/commonlinks-0.1.0-20261209-1830.tar.gz.sha256
   ```

   Die Versionsnummer setzt sich aus der Version in `pyproject.toml` und dem Build-Zeitpunkt (UTC) zusammen. Die Datei `RELEASE` im Archiv enthält zusätzlich Python-Version, Build-Zeit und Git-Commit.

---

## 4. Release auf den Server übertragen

```bash
# Auf dem Entwicklungsrechner
scp dist/commonlinks-<version>.tar.gz dist/commonlinks-<version>.tar.gz.sha256 admin@links-server:/tmp/

# Auf dem Server
cd /tmp
sha256sum -c commonlinks-<version>.tar.gz.sha256      # muss "OK" melden
tar -xzf commonlinks-<version>.tar.gz
cd commonlinks-<version>
cat RELEASE                                            # Version und Python-Version prüfen
```

Der Ort des entpackten Verzeichnisses spielt keine Rolle; das Installationsskript kopiert alles nach `/opt/commonlinks`. Nach der Installation kann `/tmp/commonlinks-<version>*` gelöscht werden.

---

## 5. TLS-Zertifikat einrichten

nginx erwartet Zertifikat und Schlüssel an diesen Orten:

| Datei | Inhalt | Rechte |
|---|---|---|
| `/etc/ssl/certs/commonlinks.crt` | Server-Zertifikat **plus Zwischenzertifikate** der internen CA (in dieser Reihenfolge, PEM) | `root:root 0644` |
| `/etc/ssl/private/commonlinks.key` | Privater Schlüssel (PEM, ohne Passphrase) | `root:root 0600` |

**Schlüssel und Zertifikatsanfrage (CSR) erzeugen** – den Hostnamen anpassen:

```bash
HOST=links.firma.intern
sudo openssl req -new -newkey rsa:3072 -nodes \
  -keyout /etc/ssl/private/commonlinks.key \
  -out /tmp/commonlinks.csr \
  -subj "/CN=$HOST" -addext "subjectAltName=DNS:$HOST"
sudo chmod 0600 /etc/ssl/private/commonlinks.key
```

`/tmp/commonlinks.csr` bei der internen CA einreichen. Das ausgestellte Zertifikat (mit Zwischenzertifikaten) ablegen:

```bash
sudo cp commonlinks-fullchain.pem /etc/ssl/certs/commonlinks.crt
sudo chmod 0644 /etc/ssl/certs/commonlinks.crt
```

Prüfen, ob Schlüssel und Zertifikat zusammenpassen (beide Ausgaben müssen gleich sein):

```bash
sudo openssl x509 -noout -pubkey -in /etc/ssl/certs/commonlinks.crt | sha256sum
sudo openssl pkey -pubout -in /etc/ssl/private/commonlinks.key | sha256sum
```

Die Clients müssen der internen CA vertrauen (üblicherweise per Gruppenrichtlinie verteilt), sonst zeigt der Browser eine Zertifikatswarnung.

**Zertifikat erneuern:** neue Datei an denselben Ort kopieren, dann `sudo nginx -t && sudo systemctl reload nginx`.

---

## 6. Erstinstallation

Voraussetzungen aus Abschnitt 2 erfüllt, Release entpackt (Abschnitt 4), Zertifikat abgelegt (Abschnitt 5).

```bash
cd /tmp/commonlinks-<version>
sudo ./deploy/install.sh --server-name links.firma.intern
```

Das Skript bricht bei jedem Fehler sofort mit einer Meldung `FEHLER: …` ab und erklärt die Ursache. Es führt diese Schritte aus:

| Schritt | Ergebnis |
|---|---|
| Voraussetzungen prüfen | root, `python3`-Version passt zum Release, nginx vorhanden, TLS-Dateien vorhanden |
| Systembenutzer | `commonlinks` (Systembenutzer ohne Login-Shell) |
| Verzeichnisse | `/opt/commonlinks` (Programm), `/srv/commonlinks` (Daten, `0750`), `/etc/commonlinks` (Konfiguration, `0750`) |
| Release installieren | `/opt/commonlinks/releases/<version>` inkl. Python-Umgebung `venv/`, offline aus den mitgelieferten Wheels, Prüfsummen werden kontrolliert |
| Konfiguration | `/etc/commonlinks/commonlinks.env` mit zufällig erzeugtem `JWT_SECRET` |
| systemd | `commonlinks.service` (aktiviert), `commonlinks-backup.timer` (aktiviert, täglich 02:30) |
| nginx | `/etc/nginx/sites-available/commonlinks.conf` (Hostname eingesetzt) + Symlink in `sites-enabled`, Snippet `/etc/nginx/snippets/commonlinks-proxy.conf` |
| Werkzeuge | `/usr/local/bin/commonlinks-cli`, `/usr/local/sbin/commonlinks-backup` |
| Aktivieren | Symlink `/opt/commonlinks/current`, Dienst starten, **Health-Check** abwarten |
| nginx | Konfiguration testen (`nginx -t`) und neu laden |

### Ersten Admin anlegen

```bash
sudo commonlinks-cli create-admin --username <name>
```

Das Passwort wird zweimal abgefragt (mindestens 12 Zeichen).

### Prüfen

```bash
systemctl status commonlinks                       # active (running)
curl -s http://127.0.0.1:8000/api/v1/health        # {"status":"ok"}
curl -sI https://links.firma.intern/ | head -n 1   # HTTP/2 200
systemctl list-timers commonlinks-backup.timer     # nächster Lauf
```

Im Browser `https://links.firma.intern` öffnen → Dashboard erscheint (leer). Über **Admin-Login** anmelden und einen ersten Link anlegen.

Optional: Die Standard-Site von nginx entfernen, falls sie nicht gebraucht wird:

```bash
sudo rm /etc/nginx/sites-enabled/default && sudo systemctl reload nginx
```

---

## 7. Update

Neues Release bauen (Abschnitt 3), übertragen und entpacken (Abschnitt 4), dann:

```bash
cd /tmp/commonlinks-<neue-version>
sudo ./deploy/install.sh
```

**Was bei einem Update passiert:**

- Das neue Release wird **neben** dem alten installiert; das alte läuft weiter, bis umgeschaltet wird.
- Nach dem Umschalten wird der Dienst neu gestartet (Unterbrechung: wenige Sekunden).
- **Startet das neue Release nicht** (Health-Check schlägt 30 Sekunden lang fehl), schaltet das Skript **automatisch auf das vorherige Release zurück** und meldet den Fehler mit den letzten Log-Zeilen.
- Ältere Releases werden entfernt; die letzten 3 bleiben für ein manuelles Rollback.

**Was ein Update nicht verändert:**

| Datei | Warum |
|---|---|
| `/etc/commonlinks/commonlinks.env` | Enthält das Secret und lokale Einstellungen. Fehlen Einstellungen, die eine neue Version einführt, gibt das Skript eine `WARNUNG` aus; dann gilt der Standardwert. Siehe `deploy/commonlinks.env.example` im Release. |
| `/etc/nginx/sites-available/commonlinks.conf` | Kann lokal angepasst sein. Änderungen der Vorlage `deploy/nginx/commonlinks.conf` müssen bei Bedarf von Hand übernommen werden – das steht dann in den Release-Notizen. |
| `/srv/commonlinks` | Daten. |

**Überschrieben** werden: die systemd-Units, das nginx-Snippet `commonlinks-proxy.conf`, `commonlinks-cli` und `commonlinks-backup`. Lokale Anpassungen am Dienst deshalb nur per `systemctl edit commonlinks` (siehe Abschnitt 11).

Empfehlung: vor jedem Update ein Backup erstellen: `sudo commonlinks-backup`.

---

## 8. Rollback

Das Installationsskript schaltet bei einem fehlgeschlagenen Start automatisch zurück. Für ein **manuelles** Rollback (z. B. weil ein Fehler erst später auffällt):

```bash
ls -lt /opt/commonlinks/releases/                 # verfügbare Releases, neuestes zuerst
readlink /opt/commonlinks/current                 # aktuell aktives Release

sudo ln -sfn /opt/commonlinks/releases/<vorherige-version> /opt/commonlinks/current
sudo systemctl restart commonlinks
sudo systemctl reload nginx
curl -s http://127.0.0.1:8000/api/v1/health       # {"status":"ok"}
```

Die Daten in `/srv/commonlinks` bleiben beim Rollback unverändert. Hat die neuere Version das Datenformat geändert (wird in den Release-Notizen erwähnt), zusätzlich das Backup von vor dem Update zurückspielen (Abschnitt 12).

---

## 9. Betrieb: Dienst, Logs, Überwachung

### Dienst

```bash
sudo systemctl status commonlinks       # Zustand
sudo systemctl restart commonlinks      # Neustart (z. B. nach Änderung der .env)
sudo systemctl stop commonlinks         # Stoppen
sudo systemctl start commonlinks        # Starten
```

Der Dienst startet beim Booten automatisch und wird bei einem Absturz nach 5 Sekunden neu gestartet.

### Logs

| Log | Befehl / Ort | Inhalt |
|---|---|---|
| Backend | `journalctl -u commonlinks -f` | Start/Stopp, Fehler, **Audit-Log** |
| Audit-Log | `journalctl -u commonlinks \| grep commonlinks.audit` | Wer hat sich wann angemeldet, welchen Link angelegt/geändert/gelöscht |
| Zugriffe | `/var/log/nginx/commonlinks.access.log` | Alle HTTP-Anfragen inkl. Client-IP |
| nginx-Fehler | `/var/log/nginx/commonlinks.error.log` | z. B. Backend nicht erreichbar, Rate-Limit ausgelöst |
| Backup | `journalctl -u commonlinks-backup` | Ergebnis der nächtlichen Backups |

Beispiele aus dem Audit-Log:

```
INFO commonlinks.audit: login username='alice'
WARNING commonlinks.audit: login failed username='alice'
INFO commonlinks.audit: link.create user='alice' id=4f0c… url='https://wiki.firma.intern'
INFO commonlinks.audit: link.delete user='alice' id=4f0c… url='https://wiki.firma.intern'
```

Die nginx-Logs werden vom Ubuntu-Standard (`logrotate`) rotiert; das Journal von `journald`.

### Überwachung

Für ein Monitoring-System eignet sich der Health-Endpunkt:

```
GET https://links.firma.intern/api/v1/health   → 200 {"status":"ok"}
```

Er prüft, ob nginx und Backend antworten.

---

## 10. Admin-Benutzer verwalten

Admins werden ausschliesslich auf dem Server verwaltet; eine Benutzerverwaltung in der Weboberfläche gibt es nicht. `commonlinks-cli` lädt die Produktionskonfiguration und läuft als Benutzer `commonlinks`.

| Aufgabe | Befehl |
|---|---|
| Admin anlegen | `sudo commonlinks-cli create-admin --username <name>` |
| Passwort zurücksetzen | `sudo commonlinks-cli set-password --username <name>` |
| Admins auflisten | `sudo commonlinks-cli list-admins` |
| Admin löschen | `sudo commonlinks-cli delete-admin --username <name>` |

Regeln für Passwörter: mindestens 12 Zeichen, höchstens 72 Bytes.

**Wichtig:** Eine bestehende Anmeldung bleibt nach `set-password` oder `delete-admin` gültig, bis das Login-Token abläuft (Standard: 8 Stunden). Um **alle** Anmeldungen sofort zu beenden, das `JWT_SECRET` ändern (Abschnitt 11).

---

## 11. Konfiguration

### Anwendung: `/etc/commonlinks/commonlinks.env`

Format: `SCHLÜSSEL=wert`, ohne Anführungszeichen, ohne Leerzeichen um `=`. Nach jeder Änderung: `sudo systemctl restart commonlinks`.

| Einstellung | Standard | Bedeutung |
|---|---|---|
| `DATA_DIR` | `/srv/commonlinks` | Datenverzeichnis. Bei Änderung auch `ReadWritePaths` im Dienst anpassen (siehe unten). |
| `JWT_SECRET` | zufällig bei Installation | Schlüssel zum Signieren der Login-Tokens, mindestens 32 Zeichen. **Ändern meldet alle Admins ab.** |
| `JWT_EXPIRE_MINUTES` | `480` | Gültigkeit einer Anmeldung in Minuten. |
| `COOKIE_SECURE` | `true` | Login-Cookie nur über HTTPS. In Produktion immer `true`. |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` oder `ERROR`. |
| `API_DOCS` | `false` | API-Dokumentation unter `/api/docs`. Bleibt aus: sie lädt Skripte aus dem Internet. |
| `BCRYPT_ROUNDS` | `12` | Aufwand für Passwort-Hashes (4–16). Normalerweise nicht ändern. |

**JWT_SECRET neu erzeugen** (meldet alle Admins ab):

```bash
NEW=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
sudo sed -i "s|^JWT_SECRET=.*|JWT_SECRET=$NEW|" /etc/commonlinks/commonlinks.env
sudo systemctl restart commonlinks
```

### Dienst: lokale Anpassungen

Die Unit-Datei wird bei jedem Update überschrieben. Eigene Anpassungen deshalb als Override anlegen; diese bleiben erhalten:

```bash
sudo systemctl edit commonlinks
```

Beispiel – anderes Datenverzeichnis zusätzlich beschreibbar machen:

```ini
[Service]
ReadWritePaths=/data/commonlinks
```

### nginx

Die Site-Konfiguration `/etc/nginx/sites-available/commonlinks.conf` gehört nach der Erstinstallation dem Betrieb und wird nicht mehr überschrieben. Typische Anpassungen:

- **Weitere Hostnamen:** in beiden `server_name`-Zeilen ergänzen, z. B. `server_name links.firma.intern links;` (das Zertifikat muss alle Namen enthalten).
- **Rate-Limit für den Login:** `rate=5r/m` (5 Versuche pro Minute und IP) und `burst=5`.

Nach jeder Änderung: `sudo nginx -t && sudo systemctl reload nginx`.

**Nicht ändern:**
- `connect-src 'self' http: https:` in der Content-Security-Policy – sonst kann der Browser den Link-Status nicht mehr prüfen (alle Links zeigen „Offline“).
- In den `location`-Blöcken kein `add_header` verwenden: nginx verwirft sonst alle Sicherheits-Header des `server`-Blocks für diese Location.

---

## 12. Backup und Restore

### Was gesichert wird

Alles in `/srv/commonlinks`: die Benutzerdatenbank, `links.json` und die Logos. Programmcode und Konfiguration müssen nicht gesichert werden (Release-Archiv bzw. Abschnitt 11) – **ausser** `/etc/commonlinks/commonlinks.env`, falls die Einstellungen angepasst wurden.

### Automatisch

Der Timer `commonlinks-backup.timer` erstellt jede Nacht um ca. 02:30 Uhr ein Archiv:

```
/var/backups/commonlinks/commonlinks-YYYYMMDD-HHMMSS.tar.gz    (Rechte 0600, nur root)
```

Archive, die älter als **30 Tage** sind, werden gelöscht. Die SQLite-Datenbank wird über die Backup-Schnittstelle von SQLite kopiert und ist damit auch bei laufendem Dienst konsistent.

```bash
systemctl list-timers commonlinks-backup.timer     # nächster/letzter Lauf
journalctl -u commonlinks-backup -n 20             # Ergebnis
ls -lh /var/backups/commonlinks/                   # vorhandene Archive
```

**Wichtig:** `/var/backups` liegt auf demselben Server. Die Archive müssen zusätzlich **auf ein anderes System** kopiert werden (z. B. durch die zentrale Datensicherung, die `/var/backups/commonlinks` erfasst).

### Manuell

```bash
sudo commonlinks-backup                      # nach /var/backups/commonlinks
sudo commonlinks-backup /mnt/nas/commonlinks # in ein anderes Verzeichnis
```

Die Aufbewahrungsdauer lässt sich anpassen, z. B. per `sudo systemctl edit commonlinks-backup.service`:

```ini
[Service]
Environment=KEEP_DAYS=90
```

### Restore

```bash
BACKUP=/var/backups/commonlinks/commonlinks-20261209-023012.tar.gz

sudo systemctl stop commonlinks

# Aktuellen Stand vorsichtshalber aufheben
sudo mv /srv/commonlinks /srv/commonlinks.before-restore

# Backup zurückspielen
sudo install -d -m 0750 -o commonlinks -g commonlinks /srv/commonlinks
sudo tar -xzf "$BACKUP" -C /srv/commonlinks
sudo chown -R commonlinks:commonlinks /srv/commonlinks

sudo systemctl start commonlinks
curl -s http://127.0.0.1:8000/api/v1/health
```

Im Browser prüfen, ob Links und Logos stimmen. Danach kann `/srv/commonlinks.before-restore` gelöscht werden.

**Restore regelmässig testen**, z. B. auf einer Test-VM: Ein Backup, das nie zurückgespielt wurde, ist kein verlässliches Backup.

---

## 13. Sicherheit

Die Seite ist nur intern erreichbar. Trotzdem gilt: Die Firewall ersetzt weder HTTPS noch Zugriffskontrolle. Umgesetzt ist:

| Massnahme | Umsetzung |
|---|---|
| Verschlüsselung | Nur HTTPS (TLS 1.2/1.3), HTTP wird umgeleitet, HSTS aktiv |
| Anmeldung | Passwörter als bcrypt-Hash; Login-Token im Cookie `HttpOnly; Secure; SameSite=Strict`, für JavaScript nicht lesbar |
| Brute-Force-Schutz | nginx: max. 5 Login-Versuche pro Minute und IP (danach HTTP 429). Fehlgeschlagene Logins im Audit-Log |
| Sicherheits-Header | Content-Security-Policy, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` |
| Uploads | Nur PNG/SVG bis 512 KB; SVGs mit Skripten oder externen Verweisen werden abgelehnt |
| Backend | Nur auf `127.0.0.1`, eigener Systembenutzer ohne Shell, keine Root-Rechte |
| systemd-Härtung | Read-only-Dateisystem (ausser `/srv/commonlinks`), keine Capabilities, kein Zugriff auf `/home`, eigene `/tmp` u. a. Prüfen mit `systemd-analyze security commonlinks` |
| Dateirechte | `/srv/commonlinks` und `/etc/commonlinks` nur für root und `commonlinks` lesbar; Backups nur für root |
| Paket-Integrität | Python-Pakete werden nur installiert, wenn ihre SHA-256-Prüfsumme mit `uv.lock` übereinstimmt |

**Zur Kenntnis:** Die Erreichbarkeitsprüfung der Links findet im Browser jedes Besuchers statt. Beim Öffnen des Dashboards sendet der Browser deshalb kurze Anfragen (`HEAD`, ohne Cookies) an alle verlinkten Adressen.

---

## 14. Fehlerbehebung

| Symptom | Wahrscheinliche Ursache | Lösung |
|---|---|---|
| `install.sh`: *Release ist für Python X gebaut, der Server hat Python Y* | Release mit falscher Python-Version gebaut | Neu bauen mit `--python-version Y` (Abschnitt 3) |
| `install.sh`: *TLS-Zertifikat fehlt* | Dateien nicht am erwarteten Ort | Abschnitt 5 |
| `install.sh`: *Release … ist bereits installiert* | Dasselbe Release wurde schon installiert | Neues Release bauen. Oder, wenn es nicht das aktive ist: `sudo rm -rf /opt/commonlinks/releases/<version>` und erneut installieren |
| `install.sh`: *Neues Release startet nicht, wechsle zurück* | Fehler beim Start der neuen Version | Log-Zeilen in der Ausgabe lesen; `journalctl -u commonlinks -n 100`. Das alte Release läuft weiter |
| `install.sh`: *nginx-Konfiguration ist fehlerhaft* | Syntaxfehler, falscher Zertifikatspfad, Schlüssel passt nicht zum Zertifikat | `sudo nginx -t` zeigt die Zeile; Abschnitt 5 (Prüfung Schlüssel/Zertifikat) |
| Browser: **502 Bad Gateway** | Backend läuft nicht | `systemctl status commonlinks`, `journalctl -u commonlinks -n 50` |
| Backend startet nicht: *jwt_secret … at least 32 characters* | `JWT_SECRET` zu kurz oder leer | Neu erzeugen (Abschnitt 11) |
| Backend startet nicht: *Permission denied* in `/srv/commonlinks` | Falsche Eigentümer, z. B. nach manuellem Kopieren | `sudo chown -R commonlinks:commonlinks /srv/commonlinks` |
| Dashboard zeigt *Links konnten nicht gelesen werden* | `links.json` beschädigt (z. B. von Hand bearbeitet) | Fehler im Journal ansehen; letzte gute Version aus dem Backup zurückspielen (Abschnitt 12). Die Anwendung überschreibt eine beschädigte Datei nie |
| Login: *Zu viele Anfragen* / HTTP 429 | Rate-Limit nach mehreren Versuchen | 1 Minute warten |
| Login klappt, aber Admin-Funktionen erscheinen nicht | Seite über `http://` statt `https://` aufgerufen, oder `COOKIE_SECURE=false` fehlt bei Tests ohne TLS | Immer `https://` verwenden |
| Nach Neustart alle abgemeldet | `JWT_SECRET` wurde geändert | Gewollt; neu anmelden |
| Alle Links zeigen **Offline** | Browser erreicht die Ziele nicht (Proxy, Netz) oder CSP `connect-src` wurde verändert | Ziel im selben Browser direkt öffnen; nginx-Konfiguration prüfen (Abschnitt 11) |
| Einzelne Links zeigen **Unbekannt** | `http://`-Link auf der HTTPS-Seite: der Browser blockiert die Prüfung (Mixed Content) | Erwartet; wenn möglich `https://`-Adresse eintragen |
| Link ist **Online**, aber die Seite zeigt einen Fehler | Der Browser kann wegen CORS nur „antwortet / antwortet nicht“ erkennen, keine 404 | Bekannte Grenze des clientseitigen Checks |
| Logo-Upload: *höchstens 512 KB* / HTTP 413 | Datei zu gross | Logo verkleinern |
| Logo-Upload: *SVG enthält …* | SVG enthält Skripte, Event-Handler oder externe Verweise | SVG bereinigen (z. B. in Inkscape als „Optimiertes SVG“ speichern) oder PNG verwenden |
| Nächtliches Backup fehlt | Timer nicht aktiv | `systemctl enable --now commonlinks-backup.timer`; `journalctl -u commonlinks-backup` |

---

## 15. Deinstallation

```bash
sudo systemctl disable --now commonlinks.service commonlinks-backup.timer
sudo rm /etc/systemd/system/commonlinks.service \
        /etc/systemd/system/commonlinks-backup.service \
        /etc/systemd/system/commonlinks-backup.timer
sudo systemctl daemon-reload

sudo rm /etc/nginx/sites-enabled/commonlinks.conf \
        /etc/nginx/sites-available/commonlinks.conf \
        /etc/nginx/snippets/commonlinks-proxy.conf
sudo systemctl reload nginx

sudo rm /usr/local/bin/commonlinks-cli /usr/local/sbin/commonlinks-backup
sudo rm -rf /opt/commonlinks /etc/commonlinks

# Daten und Backups: nur löschen, wenn sie wirklich nicht mehr gebraucht werden
sudo rm -rf /srv/commonlinks /var/backups/commonlinks
sudo userdel commonlinks
```

Zertifikat und Schlüssel (`/etc/ssl/certs/commonlinks.crt`, `/etc/ssl/private/commonlinks.key`) bei Bedarf ebenfalls entfernen.

---

## 16. Referenz: Dateien und Verzeichnisse

| Pfad | Inhalt | Eigentümer, Rechte | Bei Update |
|---|---|---|---|
| `/opt/commonlinks/releases/<version>/` | Programmcode, gebautes Frontend, `venv/` | `root`, `0755` | neu hinzugefügt |
| `/opt/commonlinks/current` | Symlink auf das aktive Release | `root` | umgeschaltet |
| `/srv/commonlinks/` | Daten: `commonlinks.db`, `links.json`, `logos/` | `commonlinks`, `0750` | unverändert |
| `/etc/commonlinks/commonlinks.env` | Konfiguration inkl. `JWT_SECRET` | `root:commonlinks`, `0640` | unverändert |
| `/etc/systemd/system/commonlinks.service` | Backend-Dienst | `root`, `0644` | überschrieben |
| `/etc/systemd/system/commonlinks-backup.{service,timer}` | Nächtliches Backup | `root`, `0644` | überschrieben |
| `/etc/nginx/sites-available/commonlinks.conf` | nginx-Site | `root`, `0644` | unverändert |
| `/etc/nginx/snippets/commonlinks-proxy.conf` | Proxy-Einstellungen für `/api/` | `root`, `0644` | überschrieben |
| `/usr/local/bin/commonlinks-cli` | Admin-Verwaltung | `root`, `0755` | überschrieben |
| `/usr/local/sbin/commonlinks-backup` | Backup-Skript | `root`, `0755` | überschrieben |
| `/etc/ssl/certs/commonlinks.crt` | TLS-Zertifikat inkl. Kette | `root`, `0644` | unverändert |
| `/etc/ssl/private/commonlinks.key` | TLS-Schlüssel | `root`, `0600` | unverändert |
| `/var/backups/commonlinks/` | Backup-Archive | `root`, `0700` | unverändert |
| `/var/log/nginx/commonlinks.*.log` | Zugriffs- und Fehlerlog | `www-data`/`adm` | unverändert |

### Inhalt des Release-Archivs

```
commonlinks-<version>/
├── RELEASE                 Version, Ziel-Python, Build-Zeit, Git-Commit
├── requirements.txt        Python-Pakete mit exakten Versionen und SHA-256-Prüfsummen
├── wheels/                 Python-Pakete für Linux x86_64 (inkl. pip)
├── backend/, models/       Backend-Code
├── frontend/dist/          Gebautes Frontend
├── pyproject.toml, uv.lock
├── docs/installation.md    Diese Anleitung
└── deploy/
    ├── install.sh                  Installation und Update
    ├── commonlinks-cli             → /usr/local/bin/commonlinks-cli
    ├── backup.sh                   → /usr/local/sbin/commonlinks-backup
    ├── commonlinks.env.example     Vorlage für /etc/commonlinks/commonlinks.env
    ├── nginx/                      Site-Vorlage und Proxy-Snippet
    └── systemd/                    Dienst, Backup-Service und -Timer
```
