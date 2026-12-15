// Baut die App nach OUT_DIR (Standard: _site). Aufruf: OUT_DIR=_site node src/build.js
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const {execSync} = require('child_process');

const SRC = __dirname;
const OUT = path.resolve(process.env.OUT_DIR || '_site');
fs.rmSync(OUT, {recursive: true, force: true});
fs.mkdirSync(OUT, {recursive: true});

// Versionshinweis: Commit-Kürzel und Datum
let version;
try {
  version = execSync('git log -1 --format="%h %cd" --date=format:"%d.%m.%Y %H:%M"', {cwd: SRC}).toString().trim();
} catch (e) { version = 'lokal'; }
if (process.env.GITHUB_SHA && version === 'lokal') version = process.env.GITHUB_SHA.slice(0, 7);

const PWA = `<link rel="manifest" href="manifest.json">
<link rel="icon" href="icon-192.png">
<link rel="apple-touch-icon" href="icon-192.png">
<script>if ('serviceWorker' in navigator) addEventListener('load', () => navigator.serviceWorker.register('sw.js'));</script>`;

let html = fs.readFileSync(path.join(SRC, 'app.html'), 'utf8')
  .replaceAll('%%VERSION%%', version)
  .replace('%%API%%', process.env.API_URL || 'https://t740.tail5cd909.ts.net:8443')
  .replace('<!--PWA-->', PWA)
  .replace('%%LOGO%%', fs.readFileSync(path.join(SRC, 'assets', 'fricke-logo.svg'), 'utf8').trim()
    .replace('<svg ', '<svg class="logo" role="img" aria-label="Fricke" '));
fs.writeFileSync(path.join(OUT, 'index.html'), html);
fs.writeFileSync(path.join(OUT, 'version.txt'), version + String.fromCharCode(10)); // App vergleicht damit (Hinweis „neue Version“)

for (const f of ['icon-192.png', 'icon-512.png']) fs.copyFileSync(path.join(SRC, 'assets', f), path.join(OUT, f));

fs.writeFileSync(path.join(OUT, 'manifest.json'), JSON.stringify({
  name: 'Azubi-Aufgaben Fricke Bremen',
  short_name: 'Azubi-Aufgaben',
  start_url: './',
  scope: './',
  display: 'standalone',
  background_color: '#f4f4f4',
  theme_color: '#FF3300',
  lang: 'de',
  icons: [
    {src: 'icon-192.png', sizes: '192x192', type: 'image/png'},
    {src: 'icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any maskable'},
  ],
}, null, 2));

// Service Worker: erst Netz, sonst Cache. Cache-Name aus dem Hash der index.html
const hash = crypto.createHash('sha1').update(html).digest('hex').slice(0, 10);
fs.writeFileSync(path.join(OUT, 'sw.js'), `const CACHE = 'azubi-${hash}';
const DATEIEN = ['./', 'index.html', 'manifest.json', 'icon-192.png', 'icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(DATEIEN))); self.skipWaiting(); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return; // GitHub-API nie cachen
  e.respondWith(fetch(e.request).then(r => {
    const kopie = r.clone(); caches.open(CACHE).then(c => c.put(e.request, kopie)); return r;
  }).catch(() => caches.match(e.request).then(r => r || caches.match('index.html'))));
});
// Push-Nachricht vom Server anzeigen, Tippen öffnet die App
self.addEventListener('push', e => {
  let n = {};
  try { n = e.data ? e.data.json() : {}; } catch (x) { n = {text: e.data ? e.data.text() : ''}; }
  e.waitUntil(self.registration.showNotification(n.titel || 'Azubi-Aufgaben',
    {body: n.text || '', icon: 'icon-192.png', badge: 'icon-192.png', tag: n.tag || 'azubi', renotify: true, lang: 'de'}));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: 'window', includeUncontrolled: true})
    .then(l => l.length ? l[0].focus() : self.clients.openWindow('./')));
});
`);

// Anleitung mit ausliefern, falls vorhanden
const anl = path.join(path.dirname(SRC), 'anleitung');
if (fs.existsSync(anl)) fs.cpSync(anl, path.join(OUT, 'anleitung'), {recursive: true});

console.log('gebaut:', OUT, '|', version);
