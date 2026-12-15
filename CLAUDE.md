# Hinweise für Claude

Web-App mit kleinem eigenen API-Server, abgeleitet aus der Vorlage der Leihwagen-App.

## Projekt

- App: „Azubi-Aufgaben“ für Fricke Nutzfahrzeuge Service GmbH, Standort Bremen. Azubis erledigen wiederkehrende Aufgaben (Müll, Werkstatt aufräumen …) und einmalige Tagesaufgaben.
- Jeder nutzt sein eigenes Handy mit eigenem Konto (Benutzername und Passwort). Rollen: `admin` (Ausbilder: Azubis und Konten, Aufgaben, Wochenplan, Verlauf, Abwesenheiten, Krankmeldungen) und `azubi`. Kein Werkstatt-Tablet.
- Nur der Wochenverantwortliche hakt ab, an seinem eigenen Handy, mit Auswahl „erledigt von“ und automatischer Uhrzeit. Der Server prüft das. Der Ausbilder sieht nur, hakt nicht ab.
- Wochenverantwortlicher: automatisch reihum (Reihenfolge der Azubi-Liste, ab `rotation.start`), Ausbilder kann einzelne Wochen fest setzen (`wochen[Montag] = azubiId`). Die Regel steht zweimal im Code (App und `server.js`), beide gleich halten.
- Vertretung: Fehlt der Verantwortliche an einem Tag (Schule, Urlaub, krank), darf zusätzlich der nächste anwesende Azubi der Reihenfolge abhaken (`abhaker()` im Server, `vertretung()` in der App, gleich halten). Azubis kennen keine Krankmeldungen, deshalb liefert `GET /api/stand` `abhaker` (Liste) und `heute`; die App nutzt das für heute.
- Feiertage Bremen (`feiertag()`, Ostern nach Gauß, in App und Server gleich): wiederkehrende Aufgaben entfallen, keine Push-Nachrichten, Krankheitstage ohne Feiertage. Einmalige Aufgaben bleiben.
- Fricke-IT-Regeln (`../Wareneinkauf Anlayse/FRICKE-IT-REGELN.md`) gelten für den Büro-PC. Diese App läuft auf Handys, nutzt aber trotzdem: alles eingebettet, kein CDN, Sicherung als `.txt`-Download und Upload über `<input type=file>`.
- UI-Texte auf Deutsch. Code-Kommentare auf Deutsch, kurz.

## Aufbau

- **Website** (GitHub Pages, Repo `FrickeHB/azubi-aufgaben`, öffentlich): https://frickehb.github.io/azubi-aufgaben/
  - Eine einzige HTML-Datei `src/app.html` mit eingebettetem CSS und JavaScript (Vanilla JS, ES2020, async/await), kein Framework, kein npm-Build.
- **API-Server** (`server/server.js`, Node.js ab 22 mit eingebautem `node:sqlite`, ohne npm-Pakete) läuft als Docker-Container auf dem T740 des Nutzers.
  - Öffentlich erreichbar nur über Tailscale Funnel: `https://t740.tail5cd909.ts.net:8443` (Port 8443, damit Traefik auf 443 unberührt bleibt; beim Build als `%%API%%` eingesetzt, zum Testen `localStorage.api`).
  - Container `azubi-server`, nur an `127.0.0.1:8790` gebunden; `server/compose.yml`, Daten in `server/data/` (SQLite, tägliche Sicherung `data/sicherung/`, 30 Stück).
  - CORS nur für die Origins in `ORIGINS` (Standard `https://frickehb.github.io`).
  - Funnel mit `--bg` eingerichtet: bleibt über Neustarts erhalten, Zertifikat erneuert Tailscale selbst. Container `restart: unless-stopped`. Einziger Ausfallgrund: Ablauf des Tailscale-Geräteschlüssels des T740 (Stand 11.12.2026: 30.05.2027), Nutzer sollte „Disable key expiry“ setzen.
- Die privaten GitHub-Repos `FrickeHB/fricke-azubi-daten`, `-status`, `-admin` stammen aus der früheren GitHub-Speicherung und werden derzeit nicht benutzt (Nutzer will sie behalten).

## Server und Konten

- Erstes Ausbilder-Konto nur mit Einmal-Code aus `data/einrichtungscode.txt` (wird angelegt, solange kein Admin existiert, danach gelöscht).
- Passwörter als scrypt-Hash, Sitzungen als zufälliges Token (nur SHA-256-Hash in der DB), 180 Tage gültig ab letzter Benutzung (jede Anfrage verlängert, höchstens einmal am Tag gespeichert), im Browser in `localStorage.sitzung`, Konto in `localStorage.konto`.
- Bremse: 10 Fehlversuche je Benutzername oder Adresse in 15 Minuten, dann 429.
- Ausbilder legt Azubi-Konten im Azubi-Dialog an (Anmeldename, Startpasswort, „Anmelden erlaubt“). Sperren oder neues Passwort beendet die Sitzungen des Kontos. Azubi löschen löscht sein Konto.
- Weitere Ausbilder-Konten (gleiche Rechte) nur auf dem Server: `docker exec -i azubi-server node admin-anlegen.js Name`, Passwort über stdin. Im Dropdown dann „Ausbilder (Benutzername)“.
- Konten nur online anlegen: der Server muss den Azubi in den Stammdaten schon kennen.
- Endpunkte: `POST /api/einrichten`, `/api/login`, `/api/logout`, `GET /api/stand`, `GET /api/benutzer`, `PUT /api/daten` (nur Admin, Versionsnummer gegen Konflikte, `erzwingen`), `POST /api/status`, `/api/abw`, `/api/konto`, `/api/konto-loeschen`, `/api/passwort`, `GET /api/gesund`.
- Server prüft beim Abhaken: Azubi-Konto, Verantwortlicher der Woche des Abhak-Zeitpunkts, Datum nicht in der Zukunft, Aufgabe existiert. Abgelehntes wird in der App gemeldet und aus der Warteschlange genommen.
- Anmeldung per Dropdown: `GET /api/benutzer` liefert ohne Anmeldung alle aktiven Konten als {benutzer, anzeige} (Ausbilder zuerst, dann Azubi-Namen). Vom Nutzer bewusst so gewählt, obwohl die Namen damit öffentlich abrufbar sind. Zuletzt benutzter Name in `localStorage.letzter_benutzer`. Ohne Liste (offline, Einrichtung) Textfeld.
- Push-Nachrichten (Web-Push, `server/push.js`, VAPID-Schlüssel in `kv.vapid`, Abos in Tabelle `push_abos`): Schalter `daten.push` beim Admin unter Optionen, aus als Standard. 7:30 Uhr was ansteht, 15 Uhr was offen ist (je einmal am Tag, bis 3 h später nachgeholt), 15 Uhr bekommt der Abhakende (Verantwortlicher oder Vertretung) statt dessen „Bitte abhaken“; sofort bei neuer Aufgabe für heute (an Zuständigen, wenn da, sonst alle Anwesenden). Nur Mo bis Fr, nur Anwesende (keine Schule, Urlaub, Krank). Ausbilder erlaubt Push unter Optionen auf seinem Handy (Abo mit Rolle admin) und bekommt einmal am Tag „Alle Aufgaben erledigt“ (`pushAllesErledigt()` nach `/api/status`, kv `pushFertig`, unabhängig vom Azubi-Schalter). Admin-Knopf „Test-Nachricht“ geht an alle mit Handy, ohne Schalter und Abwesenheit. Push nur an Push-Dienste von Google, Apple, Mozilla, Microsoft. iPhone: nur als Home-Bildschirm-App ab iOS 16.4. Azubis ohne Push sehen oben auf „Heute“ die Karte „Push-Nachrichten einschalten“ (nicht bei blockierter Erlaubnis), „Später“ blendet 2 Tage aus (`localStorage.push_spaeter`), keine Obergrenze (vom Nutzer so gewollt, anders als bei Pott&Pann). Tests nutzen `test/push_empfaenger.js` (Port 8799) und `PUSH_*`-Umgebungsvariablen aus `alle.py`.
- Krankmeldungen liefert `GET /api/stand` nur an Admin-Konten (`krank`, ebenso `konten`). Azubis können per `/api/abw` nur eigene Schule und genehmigten Urlaub schreiben und keine Einträge des Ausbilders ändern.

## Daten

- Stammdaten {azubis, aufgaben, rotation, wochen} als ein JSON-Wert mit Versionsnummer. Bei abweichender Version Banner „Server-Stand übernehmen“ / „Dieses Gerät speichern“.
- Haken `status`: {"Datum|AufgabeId": {e, von, t, q, g}}, Abwesenheiten `abw` und `krank`: {id: {id, azubi, art, von, bis, tage, notiz, erfasst, genehmigt, t, geloescht}}. Zusammenführen pro Schlüssel, neueres `t` gewinnt. Löschen als Grabstein (`geloescht: true`). Wechsel krank ↔ Schule/Urlaub: Grabstein plus neuer Eintrag mit neuer ID.
- `tage` nur bei Schule: leer = Blockunterricht. Einmalige Aufgaben bleiben bis zum Abhaken „Überfällig“, tägliche nicht.
- Statistik im Verlauf (`statistik()` in der App, nur aus `S.status`): Tage mit Aufgaben bis gestern, ab Rotationsbeginn bzw. erstem Haken, je Jahr. Ein Tag zählt für den Abhakenden des Tages (Vertretung, sonst Verantwortlicher); 100 % = alle Aufgaben des Tages erledigt. Dazu Wochenliste, Klick springt zur Woche.
- Auswertung Krankheitstage: Arbeitstage Mo bis Fr je Kalenderjahr, Feiertage in Bremen abgezogen.
- Im Browser: IndexedDB `fricke-azubi`, Store `kv`, Schlüssel `zustand` (Kopie vom Server plus Warteschlangen `pending`, `pendingAbw`, `pendingKrank`). Offline Abgehaktes wird später hochgeladen. Beim An- und Abmelden wird der Zustand geleert.
- Ablauf: Änderung, `markDirty()` bzw. Warteschlange, kurz warten, `Sync.lauf()`. Zusätzlich beim Start, bei `online`, bei `visibilitychange` und alle 3 Minuten.
- Neue Felder abwärtskompatibel einführen. Schemaänderungen der SQLite-Datenbank nur mit `CREATE TABLE IF NOT EXISTS` bzw. Migration.

## Build und Veröffentlichung

- `OUT_DIR=_site API_URL=… node src/build.js` baut nach `_site/`: `index.html` (Platzhalter `%%VERSION%%`, `%%API%%`, `%%LOGO%%`, `<!--PWA-->`), `manifest.json`, Icons, `sw.js` (erst Netz, sonst Cache, API nie cachen, Push-Anzeige), `version.txt` (App vergleicht bei jedem Abgleich und zeigt „neue Version, neu laden“), `anleitung/` falls vorhanden.
- `.github/workflows/deploy.yml` baut bei jedem Push auf `main` und veröffentlicht auf GitHub Pages.
- **Push auf `main` = sofort live.** Vor jedem Push den Nutzer fragen. Nach dem Push den Actions-Lauf abwarten und das Ergebnis melden.
- Server-Update auf dem T740: per SSH (`emanuel@100.99.146.80`, Tailscale-SSH verlangt ggf. Bestätigung im Browser), Code nach `~/apps/azubi-aufgaben`, dort `cd server && docker compose up -d --build`. Vorher fragen, der Server ist live.
- Git-Autor im öffentlichen Repo: `FrickeHB <367775434+FrickeHB@users.noreply.github.com>`. Keine privaten Namen oder E-Mail-Adressen committen.

## Design

- Farben als CSS-Variablen in `:root`. Hausfarbe `#FF3300` = Füllfarbe des Fricke-Logos (`src/assets/fricke-logo.svg`, entnommen aus `../Teamplaner/Fricke_Schichtplaner.html`, beim Build über `%%LOGO%%` eingesetzt).
- Fricke-Design wie im Schichtplaner: weißer Kopf mit Logo, Trennstrich und Titel, 3 px orangefarbene Unterlinie; Hintergrund `#f4f4f4`, Text `#1a1a1a`; weiße Karten, Radius 10 px, Schatten `0 2px 12px rgba(0,0,0,.07)`; KW als orangefarbenes Kästchen; aktiver Reiter orange. Schrift „DM Sans“ nur, wenn auf dem Gerät vorhanden (kein Google-Fonts-CDN), sonst Helvetica/Arial.
- Statusfarben: erledigt grün, überfällig dunkelrot mit Schild, Berufsschule blau, Urlaub orange, Krank dunkelrot.
- Große Touch-Ziele (Knöpfe mindestens 48 px hoch), Schrift 17 px.
- Auf der Übersicht nur das Nötigste. Was der Nutzer nicht braucht, fliegt raus.

## Sicherheit und Datenschutz

- Öffentliches App-Repo: keine echten Namen, Passwörter, Tokens, Einrichtungscodes oder E-Mail-Adressen in Code, Tests, Screenshots oder Anleitung. Beispieldaten nur mit `example.com` und erfundenen Namen.
- Echte Daten nur in der Datenbank auf dem T740. Krankmeldungen sind Gesundheitsdaten: die Freigabe durch Fricke klärt der Nutzer selbst.
- Zugangsdaten aus `.env` nie ausgeben oder in Logs schreiben.

## Testen

- Vor jedem Commit testen, nicht erst vor dem Push.
- Alles auf einmal: `python test/alle.py [namensteil]`. Baut nach `test/out/site` (API `http://localhost:8790`), startet `python -m http.server 8765` und für **jeden Test einen frischen Server** mit leerer Datenbank in `test/out/db`. Server-Log in `test/out/server-<test>.log`. Unter Windows heißt der Befehl `python`, nicht `python3`.
- `test/hilfe.py`: `seed()` richtet Ausbilder (`ausbilder`/`ausbilder-passwort`), Beispieldaten und Konten `anna.test`, `ben.beispiel`, `cem.muster` ein; `api()` für direkte Server-Aufrufe; `offline(p)` sperrt die API für eine Seite.
- Ein Testskript pro Funktion, Ausgabe `ok …` / `FEHLER …`, am Ende `ALLES OK`. `test_sicherheit.py` prüft Rollen, CORS, Bremse und Hashes direkt am Server.
- Immer auf JS-Fehler achten (`pageerror`).
- Bei Design-Änderungen Screenshot machen und ansehen, bevor committet wird.

## Arbeitsweise

- Kleine Schritte: eine Änderung, testen, committen, dann fragen, ob gepusht werden soll.
- Was nicht geht, klar sagen und begründen, dann die machbare Alternative bauen.
- Keine Fakten erfinden. Wenn etwas am Gerät nicht prüfbar ist, das sagen.
- Nutzer-Anfragen wörtlich umsetzen, nichts Ungefragtes dazubauen. Sinnvolle Ergänzungen anbieten, nicht einbauen.
- Nach jeder Funktion `CLAUDE.md` um eine Zeile ergänzen, wenn sie für spätere Arbeit wichtig ist.
- Anleitung für Kollegen als HTML mit Screenshots pflegen, daraus per Playwright ein PDF erzeugen.

## Antworten an den Nutzer

- Deutsch, kurz, direkt, ohne Werbesprache.
- Keine Gedankenstriche, keine Floskeln.
- Am Ende klar sagen: was ist fertig, was ist getestet, was ist offen, und ob gepusht wurde.
