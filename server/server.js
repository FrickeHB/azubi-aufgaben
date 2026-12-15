// Azubi-Aufgaben: kleiner API-Server mit SQLite (ohne npm-Pakete). Start: node server.js
// Umgebung: PORT (8790), DB (./data/azubi.db), ORIGINS (kommagetrennt), SICHERUNG_ORDNER (./data/sicherung)
'use strict';
const http = require('http');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const {DatabaseSync} = require('node:sqlite');

const PORT = +(process.env.PORT || 8790);
const DBPFAD = process.env.DB || path.join(__dirname, 'data', 'azubi.db');
const ORIGINS = (process.env.ORIGINS || 'https://frickehb.github.io').split(',').map(s => s.trim()).filter(Boolean);
const SICHERUNG = process.env.SICHERUNG_ORDNER || path.join(path.dirname(DBPFAD), 'sicherung');
const CODEDATEI = path.join(path.dirname(DBPFAD), 'einrichtungscode.txt');
const SITZUNG_TAGE = 180;

fs.mkdirSync(path.dirname(DBPFAD), {recursive: true});
const db = new DatabaseSync(DBPFAD);
db.exec(`PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS konten (id TEXT PRIMARY KEY, benutzer TEXT UNIQUE COLLATE NOCASE NOT NULL, hash TEXT NOT NULL,
  rolle TEXT NOT NULL CHECK (rolle IN ('admin','azubi')), azubi_id TEXT, aktiv INTEGER NOT NULL DEFAULT 1, erstellt TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sitzungen (hash TEXT PRIMARY KEY, konto_id TEXT NOT NULL REFERENCES konten(id) ON DELETE CASCADE, ablauf INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS status (k TEXT PRIMARY KEY, datum TEXT NOT NULL, v TEXT NOT NULL, t INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS abw (id TEXT PRIMARY KEY, v TEXT NOT NULL, t INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS krank (id TEXT PRIMARY KEY, v TEXT NOT NULL, t INTEGER NOT NULL);`);

// ---------- Hilfen ----------
const pad = n => String(n).padStart(2, '0');
const iso = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const ausIso = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d, 12); };
const plusTage = (s, n) => { const d = ausIso(s); d.setDate(d.getDate() + n); return iso(d); };
const wochentag = s => { const w = ausIso(s).getDay(); return w === 0 ? 7 : w; };
const montag = s => plusTage(s, 1 - wochentag(s));
const heute = () => iso(new Date());
const istDatum = s => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s);
const neueId = () => crypto.randomUUID();
const sha = s => crypto.createHash('sha256').update(s).digest('hex');

function hashPasswort(pw) {
  const salz = crypto.randomBytes(16);
  const h = crypto.scryptSync(pw, salz, 64, {N: 16384, r: 8, p: 1});
  return `scrypt$${salz.toString('hex')}$${h.toString('hex')}`;
}
function pruefePasswort(pw, gespeichert) {
  const [, salz, h] = gespeichert.split('$');
  const neu = crypto.scryptSync(pw, Buffer.from(salz, 'hex'), 64, {N: 16384, r: 8, p: 1});
  return crypto.timingSafeEqual(neu, Buffer.from(h, 'hex'));
}
const kvGet = k => { const r = db.prepare('SELECT v FROM kv WHERE k = ?').get(k); return r ? JSON.parse(r.v) : null; };
const kvSet = (k, v) => db.prepare('INSERT INTO kv (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v').run(k, JSON.stringify(v));
const leer = () => ({version: 1, azubis: [], aufgaben: [], rotation: {start: null}, wochen: {}, geaendert: null});
const daten = () => kvGet('daten') || leer();
const datenVersion = () => kvGet('datenVersion') || 0;

// Wochenverantwortlicher: gleiche Regel wie in der App
function verantwortlich(mo, d = daten()) {
  const fest = d.wochen?.[mo];
  if (fest && d.azubis.some(a => a.id === fest)) return fest;
  const liste = d.azubis.filter(a => a.aktiv !== false);
  if (!liste.length || !d.rotation?.start) return null;
  const n = Math.floor(Math.round((ausIso(mo) - ausIso(d.rotation.start)) / 864e5) / 7);
  return liste[((n % liste.length) + liste.length) % liste.length].id;
}

// Einrichtungscode: solange es kein Admin-Konto gibt, liegt ein Einmal-Code in einer Datei auf dem Server
function einrichtungPruefen() {
  const admins = db.prepare("SELECT COUNT(*) AS n FROM konten WHERE rolle = 'admin'").get().n;
  if (admins) { if (fs.existsSync(CODEDATEI)) fs.unlinkSync(CODEDATEI); return; }
  if (!fs.existsSync(CODEDATEI)) fs.writeFileSync(CODEDATEI, crypto.randomBytes(9).toString('base64url') + '\n', {mode: 0o600});
  console.log('Noch kein Ausbilder-Konto. Einrichtungscode liegt in', CODEDATEI);
}

// Tägliche Sicherung der Datenbank, 30 Stück werden behalten
function sichern() {
  try {
    fs.mkdirSync(SICHERUNG, {recursive: true});
    const ziel = path.join(SICHERUNG, `azubi-${heute()}.db`);
    if (fs.existsSync(ziel)) return;
    db.exec(`VACUUM INTO '${ziel.replace(/'/g, "''")}'`);
    const alte = fs.readdirSync(SICHERUNG).filter(f => /^azubi-\d{4}-\d{2}-\d{2}\.db$/.test(f)).sort();
    for (const f of alte.slice(0, -30)) fs.unlinkSync(path.join(SICHERUNG, f));
    console.log('Sicherung', ziel);
  } catch (e) { console.error('Sicherung fehlgeschlagen', e.message); }
}

// Anmeldeversuche begrenzen (pro Benutzername und pro Adresse)
const versuche = new Map();
function gebremst(schluessel) {
  const jetzt = Date.now(), liste = (versuche.get(schluessel) || []).filter(t => jetzt - t < 15 * 60e3);
  versuche.set(schluessel, liste);
  return liste.length >= 10;
}
const fehlversuch = s => versuche.set(s, [...(versuche.get(s) || []), Date.now()]);

// ---------- HTTP ----------
class Fehler extends Error { constructor(code, text) { super(text); this.code = code; } }
const pruefe = (bed, code, text) => { if (!bed) throw new Fehler(code, text); };

function konto(req) {
  const tok = (req.headers.authorization || '').replace(/^Bearer /, '');
  pruefe(tok, 401, 'Nicht angemeldet');
  const s = db.prepare('SELECT k.* FROM sitzungen s JOIN konten k ON k.id = s.konto_id WHERE s.hash = ? AND s.ablauf > ?').get(sha(tok), Date.now());
  pruefe(s && s.aktiv, 401, 'Bitte neu anmelden');
  return s;
}
const nurAdmin = k => pruefe(k.rolle === 'admin', 403, 'Nur für den Ausbilder');
const kontoAusgabe = k => ({id: k.id, benutzer: k.benutzer, rolle: k.rolle, azubiId: k.azubi_id, aktiv: !!k.aktiv});

function sitzungAnlegen(k) {
  const tok = crypto.randomBytes(32).toString('base64url');
  db.prepare('INSERT INTO sitzungen (hash, konto_id, ablauf) VALUES (?, ?, ?)').run(sha(tok), k.id, Date.now() + SITZUNG_TAGE * 864e5);
  db.prepare('DELETE FROM sitzungen WHERE ablauf < ?').run(Date.now());
  return {token: tok, konto: kontoAusgabe(k)};
}
const mapAus = (tabelle, where = '', ...p) => Object.fromEntries(db.prepare(`SELECT * FROM ${tabelle} ${where}`).all(...p).map(r => [r.k || r.id, JSON.parse(r.v)]));

function stand(k) {
  const ab = plusTage(heute(), -400);
  const out = {daten: daten(), version: datenVersion(), status: mapAus('status', 'WHERE datum >= ?', ab), abw: mapAus('abw'), jetzt: Date.now()};
  if (k.rolle === 'admin') {
    out.krank = mapAus('krank');
    out.konten = db.prepare('SELECT * FROM konten ORDER BY benutzer').all().map(kontoAusgabe);
  }
  return out;
}

// Einträge nach Zeitstempel zusammenführen: neuerer Stand gewinnt
function merge(tabelle, id, v, extra = {}) {
  const alt = db.prepare(`SELECT t FROM ${tabelle} WHERE ${tabelle === 'status' ? 'k' : 'id'} = ?`).get(id);
  if (alt && alt.t > v.t) return false;
  if (tabelle === 'status') db.prepare('INSERT INTO status (k, datum, v, t) VALUES (?, ?, ?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v, t = excluded.t').run(id, extra.datum, JSON.stringify(v), v.t);
  else db.prepare(`INSERT INTO ${tabelle} (id, v, t) VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET v = excluded.v, t = excluded.t`).run(id, JSON.stringify(v), v.t);
  return true;
}

const ROUTEN = {
  'POST /api/einrichten': (req, b) => {
    pruefe(fs.existsSync(CODEDATEI), 409, 'Ausbilder-Konto ist schon eingerichtet');
    pruefe(!gebremst('einrichten'), 429, 'Zu viele Versuche, bitte 15 Minuten warten');
    if (String(b.code || '').trim() !== fs.readFileSync(CODEDATEI, 'utf8').trim()) { fehlversuch('einrichten'); throw new Fehler(403, 'Einrichtungscode falsch'); }
    pruefe(/^[\w.-]{3,40}$/.test(b.benutzer || ''), 400, 'Benutzername: 3 bis 40 Zeichen, nur Buchstaben, Ziffern, Punkt, Strich');
    pruefe(String(b.passwort || '').length >= 10, 400, 'Passwort: mindestens 10 Zeichen');
    const k = {id: neueId(), benutzer: b.benutzer, hash: hashPasswort(b.passwort), rolle: 'admin', azubi_id: null, aktiv: 1, erstellt: new Date().toISOString()};
    db.prepare('INSERT INTO konten (id, benutzer, hash, rolle, azubi_id, aktiv, erstellt) VALUES (?, ?, ?, ?, ?, ?, ?)').run(k.id, k.benutzer, k.hash, k.rolle, k.azubi_id, k.aktiv, k.erstellt);
    einrichtungPruefen();
    return sitzungAnlegen(k);
  },
  'POST /api/login': (req, b) => {
    const name = String(b.benutzer || '').trim(), ip = req.socket.remoteAddress;
    pruefe(!gebremst('n:' + name.toLowerCase()) && !gebremst('ip:' + ip), 429, 'Zu viele Versuche, bitte 15 Minuten warten');
    const k = db.prepare('SELECT * FROM konten WHERE benutzer = ?').get(name);
    if (!k || !pruefePasswort(String(b.passwort || ''), k.hash)) {
      fehlversuch('n:' + name.toLowerCase()); fehlversuch('ip:' + ip);
      throw new Fehler(401, 'Benutzername oder Passwort falsch');
    }
    pruefe(k.aktiv, 403, 'Dieses Konto ist gesperrt');
    return sitzungAnlegen(k);
  },
  'POST /api/logout': req => {
    const tok = (req.headers.authorization || '').replace(/^Bearer /, '');
    db.prepare('DELETE FROM sitzungen WHERE hash = ?').run(sha(tok));
    return {ok: true};
  },
  'GET /api/stand': req => stand(konto(req)),
  'PUT /api/daten': (req, b) => {
    const k = konto(req); nurAdmin(k);
    pruefe(b.daten && Array.isArray(b.daten.azubis) && Array.isArray(b.daten.aufgaben), 400, 'Daten ungültig');
    if (!b.erzwingen && b.version !== datenVersion()) throw Object.assign(new Fehler(409, 'Anderer Stand auf dem Server'), {extra: {version: datenVersion()}});
    const v = datenVersion() + 1;
    b.daten.geaendert = new Date().toISOString();
    kvSet('daten', b.daten); kvSet('datenVersion', v);
    return {version: v};
  },
  'POST /api/status': (req, b) => {
    const k = konto(req);
    pruefe(k.rolle === 'azubi' && k.azubi_id, 403, 'Nur Azubis haken ab');
    const d = daten(), ergebnis = {ok: [], abgelehnt: []}, jetzt = Date.now();
    for (const [key, e] of Object.entries(b.eintraege || {})) {
      const [datum, aufgabe] = key.split('|');
      const t = Math.min(+e.t || jetzt, jetzt);
      const tagDerAktion = iso(new Date(t));
      const ok = istDatum(datum) && datum <= tagDerAktion && d.aufgaben.some(a => a.id === aufgabe)
        && verantwortlich(montag(tagDerAktion), d) === k.azubi_id
        && (!e.e || d.azubis.some(a => a.id === e.von));
      if (!ok) { ergebnis.abgelehnt.push(key); continue; }
      merge('status', key, {e: !!e.e, von: e.e ? e.von : (e.von || null), t, q: k.azubi_id, g: 'konto:' + k.benutzer}, {datum});
      ergebnis.ok.push(key);
    }
    return ergebnis;
  },
  'POST /api/abw': (req, b) => {
    const k = konto(req), admin = k.rolle === 'admin', ergebnis = {ok: [], abgelehnt: []}, jetzt = Date.now();
    for (const [id, x] of Object.entries(b.eintraege || {})) {
      const t = Math.min(+x.t || jetzt, jetzt);
      const art = x.art;
      const gueltig = ['schule', 'urlaub', 'krank'].includes(art) && istDatum(x.von) && istDatum(x.bis) && x.von <= x.bis && x.azubi;
      const altAbw = db.prepare('SELECT v FROM abw WHERE id = ?').get(id);
      const alt = altAbw ? JSON.parse(altAbw.v) : null;
      let ok = gueltig;
      if (ok && !admin) {
        // Azubi: nur Schule/Urlaub, nur für sich, keine Einträge des Ausbilders ändern
        ok = art !== 'krank' && x.azubi === k.azubi_id && (!alt || (alt.azubi === k.azubi_id && alt.erfasst !== 'admin'))
          && (art !== 'urlaub' || x.genehmigt === true || x.geloescht);
      }
      if (!ok) { ergebnis.abgelehnt.push(id); continue; }
      const v = {id, azubi: x.azubi, art, von: x.von, bis: x.bis, tage: Array.isArray(x.tage) ? x.tage.filter(n => n >= 1 && n <= 7) : [],
        notiz: String(x.notiz || '').slice(0, 200), erfasst: admin ? (alt?.erfasst || x.erfasst || 'admin') : 'azubi:' + k.azubi_id,
        genehmigt: x.genehmigt === true || undefined, t, geloescht: x.geloescht ? true : undefined};
      merge(art === 'krank' ? 'krank' : 'abw', id, v);
      ergebnis.ok.push(id);
    }
    return ergebnis;
  },
  'POST /api/konto': (req, b) => { // Admin legt Konten an oder ändert sie
    const k = konto(req); nurAdmin(k);
    const alt = b.id ? db.prepare('SELECT * FROM konten WHERE id = ?').get(b.id) : null;
    pruefe(!b.id || alt, 404, 'Konto nicht gefunden');
    pruefe(/^[\w.-]{3,40}$/.test(b.benutzer || ''), 400, 'Benutzername: 3 bis 40 Zeichen, nur Buchstaben, Ziffern, Punkt, Strich');
    pruefe(!b.passwort || String(b.passwort).length >= 8, 400, 'Passwort: mindestens 8 Zeichen');
    pruefe(alt || b.passwort, 400, 'Für ein neues Konto bitte ein Passwort vergeben');
    const doppelt = db.prepare('SELECT id FROM konten WHERE benutzer = ? AND id != ?').get(b.benutzer, b.id || '');
    pruefe(!doppelt, 409, 'Benutzername ist schon vergeben');
    if (alt) {
      pruefe(alt.rolle === 'azubi' || alt.id === k.id, 403, 'Andere Ausbilder-Konten nicht änderbar');
      db.prepare('UPDATE konten SET benutzer = ?, aktiv = ? WHERE id = ?').run(b.benutzer, alt.id === k.id ? 1 : (b.aktiv === false ? 0 : 1), alt.id);
      if (b.passwort) db.prepare('UPDATE konten SET hash = ? WHERE id = ?').run(hashPasswort(b.passwort), alt.id);
      if (b.passwort || b.aktiv === false) db.prepare('DELETE FROM sitzungen WHERE konto_id = ? AND konto_id != ?').run(alt.id, k.id);
      return {id: alt.id};
    }
    pruefe(b.azubiId && daten().azubis.some(a => a.id === b.azubiId), 400, 'Azubi unbekannt, erst speichern und abgleichen');
    pruefe(!db.prepare('SELECT id FROM konten WHERE azubi_id = ?').get(b.azubiId), 409, 'Dieser Azubi hat schon ein Konto');
    const id = neueId();
    db.prepare('INSERT INTO konten (id, benutzer, hash, rolle, azubi_id, aktiv, erstellt) VALUES (?, ?, ?, ?, ?, ?, ?)')
      .run(id, b.benutzer, hashPasswort(b.passwort), 'azubi', b.azubiId, b.aktiv === false ? 0 : 1, new Date().toISOString());
    return {id};
  },
  'POST /api/konto-loeschen': (req, b) => {
    const k = konto(req); nurAdmin(k);
    const alt = db.prepare('SELECT * FROM konten WHERE id = ?').get(b.id || '');
    pruefe(alt && alt.rolle === 'azubi', 404, 'Konto nicht gefunden');
    db.prepare('DELETE FROM konten WHERE id = ?').run(alt.id);
    return {ok: true};
  },
  'POST /api/passwort': (req, b) => { // eigenes Passwort ändern
    const k = konto(req);
    pruefe(pruefePasswort(String(b.alt || ''), k.hash), 403, 'Bisheriges Passwort falsch');
    pruefe(String(b.neu || '').length >= (k.rolle === 'admin' ? 10 : 8), 400, `Neues Passwort: mindestens ${k.rolle === 'admin' ? 10 : 8} Zeichen`);
    db.prepare('UPDATE konten SET hash = ? WHERE id = ?').run(hashPasswort(b.neu), k.id);
    const tok = (req.headers.authorization || '').replace(/^Bearer /, '');
    db.prepare('DELETE FROM sitzungen WHERE konto_id = ? AND hash != ?').run(k.id, sha(tok));
    return {ok: true};
  },
  'GET /api/gesund': () => ({ok: true, einrichtung: fs.existsSync(CODEDATEI)}),
  // Für das Dropdown bei der Anmeldung: aktive Konten ohne Anmeldung abrufbar (vom Nutzer so gewünscht, Namen sind damit öffentlich)
  'GET /api/benutzer': () => {
    const d = daten(), alle = db.prepare('SELECT * FROM konten WHERE aktiv = 1').all();
    const mehrAdmins = alle.filter(k => k.rolle === 'admin').length > 1; // dann Benutzername dazu, sonst zweimal „Ausbilder“
    return alle.map(k => ({
      benutzer: k.benutzer, rolle: k.rolle,
      anzeige: k.rolle === 'admin' ? (mehrAdmins ? `Ausbilder (${k.benutzer})` : 'Ausbilder') :(d.azubis.find(a => a.id === k.azubi_id)?.name || k.benutzer),
    })).sort((a, b) => (a.rolle === b.rolle ? a.anzeige.localeCompare(b.anzeige, 'de') : a.rolle === 'admin' ? -1 : 1))
      .map(({benutzer, anzeige}) => ({benutzer, anzeige}));
  },
};

const server = http.createServer((req, res) => {
  const origin = req.headers.origin;
  const kopf = {'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'};
  if (origin && ORIGINS.includes(origin)) Object.assign(kopf, {'Access-Control-Allow-Origin': origin, 'Vary': 'Origin',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, PUT, OPTIONS', 'Access-Control-Max-Age': '600'});
  const senden = (code, body) => { res.writeHead(code, kopf); res.end(JSON.stringify(body)); };
  if (req.method === 'OPTIONS') return senden(204, {});
  let roh = '', zuGross = false;
  req.on('data', c => { roh += c; if (roh.length > 1e6) { zuGross = true; req.destroy(); } });
  req.on('end', () => {
    if (zuGross) return;
    const route = ROUTEN[`${req.method} ${req.url.split('?')[0]}`];
    if (!route) return senden(404, {fehler: 'Nicht gefunden'});
    try {
      const body = roh ? JSON.parse(roh) : {};
      senden(200, route(req, body));
    } catch (e) {
      if (e instanceof Fehler) return senden(e.code, {fehler: e.message, ...(e.extra || {})});
      if (e instanceof SyntaxError) return senden(400, {fehler: 'Ungültige Anfrage'});
      console.error(e); senden(500, {fehler: 'Serverfehler'});
    }
  });
});

einrichtungPruefen();
sichern(); setInterval(sichern, 60 * 60e3);
server.listen(PORT, () => console.log(`Azubi-Server auf Port ${PORT}, erlaubt: ${ORIGINS.join(', ')}`));
