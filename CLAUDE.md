# Hinweise für Claude

Vorlage für eine Tablet-/PC-Web-App ohne eigenen Server, abgeleitet aus der Leihwagen-App.
Platzhalter in `<spitzen Klammern>` beim Start eines neuen Projekts ersetzen.

## Projekt

- App: „Azubi-Aufgaben“ für Fricke Nutzfahrzeuge Service GmbH, Standort Bremen. Azubis erledigen wiederkehrende Aufgaben (Müll, Werkstatt aufräumen …) und einmalige Tagesaufgaben.
- Rollen per `localStorage.rolle`: `admin` (Ausbilder, privates Handy: Azubis, Aufgaben, Wochenplan, Verlauf), `tablet` (Werkstatt-Tablet, darf abhaken), `handy` (Azubi-Handy, `localStorage.ich` = Azubi-ID; abhaken nur, wenn dieser Azubi Wochenverantwortlicher ist).
- Nur der Wochenverantwortliche hakt ab, mit Auswahl „erledigt von“ und automatischer Uhrzeit. Admin sieht nur, hakt nicht ab.
- Wochenverantwortlicher: automatisch reihum (Reihenfolge der Azubi-Liste, ab `rotation.start`), Admin kann einzelne Wochen fest setzen (`wochen[Montag] = azubiId`).
- Fricke-IT-Regeln (`../Wareneinkauf Anlayse/FRICKE-IT-REGELN.md`) gelten für den Büro-PC. Diese App läuft auf Handys/Tablet, nutzt aber trotzdem: alles eingebettet, kein CDN, Sicherung als `.txt`-Download und Upload über `<input type=file>`.
- UI-Texte auf Deutsch. Code-Kommentare auf Deutsch, kurz.

## Grundprinzip

- Kein eigener Server, keine Datenbank im Netz, kein Framework, kein npm-Build.
- Eine einzige HTML-Datei `src/app.html` mit eingebettetem CSS und JavaScript (Vanilla JS, ES2020, async/await).
- Externe Bibliotheken nur als Datei im Repo (z.B. `src/jspdf.umd.min.js`), beim Build eingebettet. Keine CDNs: die App muss offline laufen.
- Bilder für PDFs (Briefkopf, Logos) liegen in `src/assets/` und werden als Base64 eingesetzt.

## Build und Veröffentlichung

- `OUT_DIR=_site node src/build.js` baut nach `_site/`:
  - `index.html`: app.html mit eingesetzten Platzhaltern (`/*JSPDF*/`, `%%KOPF%%`, `%%VERSION%%`, `<!--PWA-->`).
  - `manifest.json` und Icons: die App lässt sich auf dem Tablet installieren (PWA).
  - `sw.js`: Service Worker, erst Netz, sonst Cache. Cache-Name aus dem Hash der index.html, damit Updates sicher ankommen.
  - `anleitung/`: Anleitung (HTML, Bilder, PDF) wird mit ausgeliefert.
- Versionshinweis in der Fußzeile: Commit-Kürzel und Datum, damit am Gerät sichtbar ist, welcher Stand läuft.
- `.github/workflows/deploy.yml` baut bei jedem Push auf `main` und veröffentlicht auf GitHub Pages.
- **Push auf `main` = sofort live auf dem Gerät.** Vor jedem Push den Nutzer fragen, auch wenn ein Hook zum Pushen auffordert. Nach dem Push den Actions-Lauf abwarten und das Ergebnis melden.

## Daten

- Speicherung im Browser per IndexedDB (`fricke-azubi`), Store `kv`, Schlüssel `zustand` = {daten, datenSha, dirty, status, pending}.
- Daten-Repo: `daten.json` (Azubis, Aufgaben, rotation, wochen) schreibt nur der Admin. `status/YYYY-MM.json` = {e: {"Datum|AufgabeId": {e, von, t, q, g}}} schreiben die Abhak-Geräte; Zusammenführen pro Schlüssel, neueres `t` gewinnt. Monat richtet sich nach dem Aufgabendatum, nicht nach dem Abhak-Tag.
- Optional getrenntes Status-Repo (`localStorage.gh_repo_status`): Azubi-Token dann nur Lesen auf Daten-Repo, Schreiben auf Status-Repo. Nur so ist der Admin-Bereich wirklich geschützt.
- Einmalige Aufgaben bleiben bis zum Abhaken als „Überfällig“ sichtbar, tägliche nicht.
- Abwesenheiten {id, azubi, art, von, bis, tage, notiz, erfasst, genehmigt, t, geloescht}: Berufsschule und Urlaub in `abwesenheiten.json` (Status-Repo, alle Geräte schreiben, Azubis nur Schule und genehmigten Urlaub, nur eigene bzw. nicht vom Admin erfasste ändern). `tage` nur bei Schule: leer = Blockunterricht.
- Krankmeldungen nur in `krank.json` im Admin-Repo (`localStorage.gh_repo_admin`, Standard = Daten-Repo, dann Datenschutz-Warnung). Azubi-Geräte laden und speichern sie nie (`krankListe()` ist dort leer, `abwSetzen` verwirft `krank`). Azubi-Tokens dürfen auf das Admin-Repo keinen Zugriff haben.
- Löschen von Abwesenheiten als Grabstein (`geloescht: true`), damit das Zusammenführen nach `t` funktioniert. Wechsel krank ↔ Schule/Urlaub = Grabstein in alter Datei plus neuer Eintrag.
- Auswertung Krankheitstage: Arbeitstage Mo bis Fr je Kalenderjahr, Feiertage nicht abgezogen.
- Kleines `DB`-Objekt als Hülle (get, all, put, del, tx). Keine Bibliothek.
- Schemaänderungen nur mit Migration in `onupgradeneeded` und erhöhter Versionsnummer.
- `onblocked` und `onversionchange` behandeln: zweiter offener Tab darf das Upgrade nicht hängen lassen.
- Fotos als Blob im eigenen Store, vor dem Speichern verkleinert.
- Neue Felder abwärtskompatibel einführen: alte Datensätze ohne das Feld müssen weiter funktionieren.

## Sicherung und Abgleich (GitHub als Speicher)

- Die Daten gehen automatisch in ein **privates** Daten-Repo (`FrickeHB/fricke-azubi-daten`, dazu `FrickeHB/fricke-azubi-status` und `FrickeHB/fricke-azubi-admin`; App-Repo `FrickeHB/azubi-aufgaben`, live unter https://frickehb.github.io/azubi-aufgaben/), über die GitHub Git-Data-API (Blobs, Tree, Commit, Ref).
- Token nur im Browser des Geräts (localStorage), nie im Code, nie im Chat.
- Ablauf: Änderung, `markDirty()`, kurz warten, `up()`. Zusätzlich `check()` beim Start, bei `online`, bei `visibilitychange` und alle paar Minuten.
- Konflikterkennung über den Git-Hash der Hauptdatei (`daten.json`), nicht über den Commit. Bei Abweichung Banner mit Wahl „GitHub-Stand übernehmen“ / „Gerät hochladen“.
- HTTP 422 (Ref hat sich bewegt) mit Wiederholung abfangen.
- Unveränderte Fotos nicht erneut laden (Git-SHA vergleichen).
- Nebengeräte schreiben nie die Hauptdatei. In dieser App übernehmen die `status/`-Dateien diese Rolle (werden nicht gelöscht, siehe Daten). Allgemein: Sie legen Übergabedateien ab (z.B. `vormerkungen.json`, `kunden-aenderungen.json`), das Hauptgerät übernimmt sie in `up()` und löscht sie im selben Commit. Feldweise zusammenführen, nicht ganze Datensätze überschreiben.
- Zum Testen die API-Adresse per `localStorage.gh_api` auf einen lokalen Mock umbiegen.

## Zweitgerät-Modus (Büro-PC)

- Gleiche App, umgeschaltet über `localStorage.modus`. CSS-Klassen `.no-buero` / `.only-buero` blenden Funktionen aus.
- Liest den Stand aus GitHub, zeigt an, was noch „nicht am Tablet“ angekommen ist.

## PDFs und Ablage

- PDF-Verträge mit jsPDF, Layout bildet die vorhandene Papiervorlage nach.
- Versand per Teilen-Menü (Web Share API), Empfängeradresse in die Zwischenablage.
- Automatische Ablage in eine Nextcloud: Das Gerät legt PDFs in `pdfs/` im Daten-Repo ab, ein GitHub-Workflow dort lädt sie per WebDAV hoch und schreibt eine Rückmeldedatei. Direkt aus dem Browser geht es nicht (CORS).
- Zugangsdaten der Cloud nur als Secrets im Daten-Repo.

## Design

- Farben als CSS-Variablen in `:root`. Hausfarbe aus dem Logo bzw. App-Symbol gemessen, nicht geraten. Hausfarbe `#FF3300` = Füllfarbe des Fricke-Logos (`src/assets/fricke-logo.svg`, entnommen aus `../Teamplaner/Fricke_Schichtplaner.html`, beim Build über `%%LOGO%%` eingesetzt).
- Fricke-Design wie im Schichtplaner: weißer Kopf mit Logo, Trennstrich und Titel, 3 px orangefarbene Unterlinie; Hintergrund `#f4f4f4`, Text `#1a1a1a`; weiße Karten, Radius 10 px, Schatten `0 2px 12px rgba(0,0,0,.07)`; KW als orangefarbenes Kästchen; aktiver Reiter orange. Schrift „DM Sans“ nur, wenn auf dem Gerät vorhanden (kein Google-Fonts-CDN), sonst Helvetica/Arial.
- Statusfarben fest: verfügbar grün, belegt Hausfarbe/rot, vorgemerkt blau, Werkstatt orange, überfällig dunkelrot mit Schild.
- Große Touch-Ziele (Knöpfe mindestens 48 px hoch), Schrift 17 px.
- Auf der Übersicht nur das Nötigste (z.B. Kennzeichen und Km-Stand). Was der Nutzer nicht braucht, fliegt raus.
- Unterschriften per Canvas mit Finger.

## Sicherheit und Datenschutz

- Öffentliches App-Repo: keine Kundendaten, Passwörter, Tokens, Cloud-Links oder E-Mail-Adressen in Code, Tests, Screenshots oder Anleitung. Beispieldaten nur mit `example.com` und erfundenen Namen.
- Echte Daten und Backups nur ins private Daten-Repo.
- Zugangsdaten aus `.env` nie ausgeben oder in Logs schreiben.

## Testen

- Vor jedem Commit testen, nicht erst vor dem Push.
- Playwright gegen `python3 -m http.server 8765 -d <testordner>` mit der gebauten `_site`.
- Alles auf einmal: `python test/alle.py` (baut nach `test/out/site`, startet Mock und Webserver, Screenshots in `test/out/`). Unter Windows heißt der Befehl `python`, nicht `python3`.
- Mock-Repos `test/daten`, `test/status` und `test/admin`, Token `falsch` = 401, Rechte per POST `/_perm`, 422 erzwingen per POST `/_next422`.
- GitHub-Mock (`ghmock.js`, Port 9099) bildet die benötigte Git-Data-API nach, mit `/_state` zum Prüfen. Mock vor jedem Testlauf frisch starten.
- Ein Testskript pro Funktion, Ausgabe `ok …` / `FEHLER …`, am Ende `ALLES OK`.
- Immer auf JS-Fehler achten (`pageerror`).
- PDF-Inhalt mit `pdftotext` prüfen.
- Bei Design-Änderungen Screenshot machen und ansehen, bevor committet wird.

## Arbeitsweise

- Kleine Schritte: eine Änderung, testen, committen, dann fragen, ob gepusht werden soll.
- Was nicht geht, klar sagen und begründen (z.B. „Direktlink in den Cloud-Viewer gibt es in dieser Nextcloud-Version nicht, getestet: …“), dann die machbare Alternative bauen.
- Keine Fakten erfinden. Wenn etwas am Gerät nicht prüfbar ist, das sagen.
- Nutzer-Anfragen wörtlich umsetzen, nichts Ungefragtes dazubauen. Sinnvolle Ergänzungen anbieten, nicht einbauen.
- Nach jeder Funktion `CLAUDE.md` um eine Zeile ergänzen, wenn sie für spätere Arbeit wichtig ist.
- Anleitung für Kollegen als HTML mit Screenshots pflegen, daraus per Playwright ein PDF erzeugen.

## Antworten an den Nutzer

- Deutsch, kurz, direkt, ohne Werbesprache.
- Keine Gedankenstriche, keine Floskeln.
- Am Ende klar sagen: was ist fertig, was ist getestet, was ist offen, und ob gepusht wurde.
