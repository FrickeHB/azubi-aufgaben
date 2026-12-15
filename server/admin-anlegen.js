// Weiteres Ausbilder-Konto (Rolle admin) direkt in der Datenbank anlegen.
// Aufruf: echo 'passwort' | node admin-anlegen.js Benutzername   (Passwort über stdin, nicht als Argument)
// Im Container: docker exec -i azubi-server node admin-anlegen.js Benutzername
'use strict';
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const {DatabaseSync} = require('node:sqlite');

const DBPFAD = process.env.DB || path.join(__dirname, 'data', 'azubi.db');
const benutzer = process.argv[2] || '';
const passwort = fs.readFileSync(0, 'utf8').replace(/\r?\n$/, '');

if (!/^[\w.-]{3,40}$/.test(benutzer)) { console.error('Benutzername: 3 bis 40 Zeichen, nur Buchstaben, Ziffern, Punkt, Strich'); process.exit(1); }
if (passwort.length < 10) { console.error('Passwort: mindestens 10 Zeichen'); process.exit(1); }
if (!fs.existsSync(DBPFAD)) { console.error('Datenbank nicht gefunden: ' + DBPFAD); process.exit(1); }

const db = new DatabaseSync(DBPFAD);
db.exec('PRAGMA busy_timeout = 5000');
if (db.prepare('SELECT id FROM konten WHERE benutzer = ?').get(benutzer)) { console.error('Benutzername ist schon vergeben'); process.exit(1); }

// gleiches Format wie hashPasswort() in server.js
const salz = crypto.randomBytes(16);
const hash = `scrypt$${salz.toString('hex')}$${crypto.scryptSync(passwort, salz, 64, {N: 16384, r: 8, p: 1}).toString('hex')}`;
db.prepare('INSERT INTO konten (id, benutzer, hash, rolle, azubi_id, aktiv, erstellt) VALUES (?, ?, ?, ?, ?, ?, ?)')
  .run(crypto.randomUUID(), benutzer, hash, 'admin', null, 1, new Date().toISOString());
console.log(`Ausbilder-Konto „${benutzer}“ angelegt.`);
