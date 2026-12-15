// Test-Push-Dienst: erzeugt Abos, prüft VAPID-Signatur, entschlüsselt (RFC 8291) und schreibt jede Nachricht als JSON-Zeile.
// Aufruf: node test/push_empfaenger.js PORT LOGDATEI   -> gibt die Schlüssel als JSON-Zeile aus
// Pfad /weg/... antwortet 410 (Abo abgelaufen)
'use strict';
const http = require('http'), crypto = require('crypto'), fs = require('fs');
const [port, logdatei] = [+process.argv[2], process.argv[3]];

const ecdh = crypto.createECDH('prime256v1'), uaPub = ecdh.generateKeys(), auth = crypto.randomBytes(16);
console.log(JSON.stringify({p256dh: uaPub.toString('base64url'), auth: auth.toString('base64url')}));

function entschluesseln(body) {
  const salz = body.subarray(0, 16), idlen = body[20], asPub = body.subarray(21, 21 + idlen), rest = body.subarray(21 + idlen);
  const geteilt = ecdh.computeSecret(asPub);
  const ikm = Buffer.from(crypto.hkdfSync('sha256', geteilt, auth, Buffer.concat([Buffer.from('WebPush: info\0'), uaPub, asPub]), 32));
  const cek = Buffer.from(crypto.hkdfSync('sha256', ikm, salz, Buffer.from('Content-Encoding: aes128gcm\0'), 16));
  const nonce = Buffer.from(crypto.hkdfSync('sha256', ikm, salz, Buffer.from('Content-Encoding: nonce\0'), 12));
  const d = crypto.createDecipheriv('aes-128-gcm', cek, nonce);
  d.setAuthTag(rest.subarray(-16));
  const klar = Buffer.concat([d.update(rest.subarray(0, -16)), d.final()]);
  return JSON.parse(klar.subarray(0, klar.lastIndexOf(2)).toString());
}

function jwtPruefen(kopf, origin) {
  const m = /^vapid t=([^,]+), k=(.+)$/.exec(kopf || '');
  if (!m) return false;
  const [h, p, s] = m[1].split('.'), roh = Buffer.from(m[2], 'base64url');
  const key = crypto.createPublicKey({key: {kty: 'EC', crv: 'P-256', x: roh.subarray(1, 33).toString('base64url'), y: roh.subarray(33).toString('base64url')}, format: 'jwk'});
  const inhalt = JSON.parse(Buffer.from(p, 'base64url'));
  return crypto.verify('sha256', Buffer.from(h + '.' + p), {key, dsaEncoding: 'ieee-p1363'}, Buffer.from(s, 'base64url'))
    && inhalt.aud === origin && inhalt.exp > Date.now() / 1000 && /^https:/.test(inhalt.sub);
}

http.createServer((req, res) => {
  const teile = [];
  req.on('data', c => teile.push(c));
  req.on('end', () => {
    const eintrag = {pfad: req.url, jwt: jwtPruefen(req.headers.authorization, `http://127.0.0.1:${port}`), enc: req.headers['content-encoding']};
    try { Object.assign(eintrag, entschluesseln(Buffer.concat(teile))); } catch (e) { eintrag.fehler = e.message; }
    fs.appendFileSync(logdatei, JSON.stringify(eintrag) + '\n');
    res.writeHead(req.url.startsWith('/weg/') ? 410 : 201); res.end();
  });
}).listen(port, '127.0.0.1');
