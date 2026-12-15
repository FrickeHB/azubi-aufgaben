// Web-Push ohne npm-Pakete: VAPID (RFC 8292) und verschlüsselte Nachricht (RFC 8291, aes128gcm)
'use strict';
const crypto = require('crypto');

const b64 = b => Buffer.from(b).toString('base64url');

// Schlüsselpaar des Servers, einmal erzeugt und in der Datenbank gespeichert
function vapidErzeugen() {
  const {publicKey, privateKey} = crypto.generateKeyPairSync('ec', {namedCurve: 'prime256v1'});
  const j = publicKey.export({format: 'jwk'});
  const roh = Buffer.concat([Buffer.from([4]), Buffer.from(j.x, 'base64url'), Buffer.from(j.y, 'base64url')]);
  return {oeffentlich: b64(roh), privat: privateKey.export({format: 'jwk'})};
}

function jwt(endpoint, vapid, sub) {
  const kopf = b64(JSON.stringify({typ: 'JWT', alg: 'ES256'}));
  const inhalt = b64(JSON.stringify({aud: new URL(endpoint).origin, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub}));
  const sig = crypto.sign('sha256', Buffer.from(kopf + '.' + inhalt),
    {key: crypto.createPrivateKey({key: vapid.privat, format: 'jwk'}), dsaEncoding: 'ieee-p1363'});
  return kopf + '.' + inhalt + '.' + b64(sig);
}

function verschluesseln(abo, text) {
  const uaPub = Buffer.from(abo.p256dh, 'base64url'), auth = Buffer.from(abo.auth, 'base64url');
  const ecdh = crypto.createECDH('prime256v1'), asPub = ecdh.generateKeys();
  const geteilt = ecdh.computeSecret(uaPub);
  const ikm = Buffer.from(crypto.hkdfSync('sha256', geteilt, auth, Buffer.concat([Buffer.from('WebPush: info\0'), uaPub, asPub]), 32));
  const salz = crypto.randomBytes(16);
  const cek = Buffer.from(crypto.hkdfSync('sha256', ikm, salz, Buffer.from('Content-Encoding: aes128gcm\0'), 16));
  const nonce = Buffer.from(crypto.hkdfSync('sha256', ikm, salz, Buffer.from('Content-Encoding: nonce\0'), 12));
  const c = crypto.createCipheriv('aes-128-gcm', cek, nonce);
  const geheim = Buffer.concat([c.update(Buffer.concat([Buffer.from(text), Buffer.from([2])])), c.final(), c.getAuthTag()]);
  const kopf = Buffer.alloc(21);
  salz.copy(kopf, 0); kopf.writeUInt32BE(4096, 16); kopf[20] = asPub.length;
  return Buffer.concat([kopf, asPub, geheim]);
}

// Nur die Push-Dienste von Google, Apple, Mozilla und Microsoft (kein Versand an beliebige Adressen)
const DIENSTE = /(^|\.)(fcm\.googleapis\.com|android\.googleapis\.com|push\.services\.mozilla\.com|push\.apple\.com|notify\.windows\.com)$/;
function zielErlaubt(endpoint, testZiel) {
  if (testZiel && endpoint.startsWith(testZiel)) return true;
  try { const u = new URL(endpoint); return u.protocol === 'https:' && !u.port && DIENSTE.test(u.hostname); } catch (e) { return false; }
}

// Gibt den HTTP-Status des Push-Dienstes zurück (201 = angenommen, 404/410 = Abo ungültig)
async function senden(abo, nachricht, vapid, sub) {
  const r = await fetch(abo.endpoint, {
    method: 'POST', signal: AbortSignal.timeout(15000),
    headers: {'Content-Type': 'application/octet-stream', 'Content-Encoding': 'aes128gcm', TTL: '43200', Urgency: 'high',
      Authorization: `vapid t=${jwt(abo.endpoint, vapid, sub)}, k=${vapid.oeffentlich}`},
    body: verschluesseln(abo, JSON.stringify(nachricht)),
  });
  return r.status;
}

module.exports = {vapidErzeugen, zielErlaubt, senden};
