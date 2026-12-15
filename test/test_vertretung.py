# Vertretung, wenn der Wochenverantwortliche fehlt; Feiertage in Bremen; Hinweis auf neue App-Version
import json, subprocess, time
from playwright.sync_api import sync_playwright
from hilfe import *

H = heute()
t_admin = seed()
tok = {a: login(BENUTZER[a], PW[a])['token'] for a in PW}
haken = lambda a, auf: api('POST', '/api/status', {'eintraege': {f'{H}|{auf}': {'e': True, 'von': a, 't': 0}}}, tok[a])[1]

# --- Feiertage: App und Server rechnen gleich und stimmen mit der Liste des Tests überein ---
js = '''
const fs = require('fs'), pad = n => String(n).padStart(2, '0');
const iso = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const ausIso = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d, 12); };
const plusTage = (s, n) => { const d = ausIso(s); d.setDate(d.getDate() + n); return iso(d); };
const teil = q => fs.readFileSync(q, 'utf8').match(/function ostern[\\s\\S]*?\\r?\\nfunction feiertag[\\s\\S]*?\\r?\\n}\\r?\\n/)[0];
const aus = {};
for (const q of ['server/server.js', 'src/app.html']) {
  const f = new Function('pad', 'plusTage', teil(q) + 'return feiertag;')(pad, plusTage);
  aus[q] = [];
  for (let d = '2024-01-01'; d <= '2035-12-31'; d = plusTage(d, 1)) if (f(d)) aus[q].push(d);
}
console.log(JSON.stringify(aus));
'''
aus = json.loads(subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout)
soll = sorted(d.isoformat() for j in range(2024, 2036) for d in feiertage(j))
ok(aus['server/server.js'] == soll, f'Server: Feiertage 2024 bis 2035 richtig ({len(soll)})')
ok(aus['src/app.html'] == soll, 'App: Feiertage 2024 bis 2035 richtig')
ok('2026-04-03' in soll and '2026-10-31' in soll and '2026-05-14' in soll, 'Karfreitag, Reformationstag, Himmelfahrt 2026 enthalten')

# --- Vertretung über die API: Anna ist diese Woche verantwortlich ---
ok(stand(tok['a2'])['abhaker'] == ['a1'], 'ohne Abwesenheit: nur Anna')
ok(haken('a2', 't1')['abgelehnt'] == [f'{H}|t1'], 'Ben darf nicht abhaken, solange Anna da ist')
api('POST', '/api/abw', {'eintraege': {'k1': {'azubi': 'a1', 'art': 'krank', 'von': H, 'bis': H, 't': 0}}}, t_admin)
st = stand(tok['a3'])
ok(st['abhaker'] == ['a1', 'a2'] and st['heute'] == H, 'Anna krank: Ben ist Vertretung')
ok('krank' not in st, 'Azubi bekommt trotzdem keine Krankmeldungen')
ok(haken('a2', 't1')['ok'] == [f'{H}|t1'], 'Vertretung Ben darf abhaken')
ok(haken('a3', 't2')['abgelehnt'] == [f'{H}|t2'], 'Cem darf nicht abhaken')
api('POST', '/api/abw', {'eintraege': {'s1': {'azubi': 'a2', 'art': 'schule', 'von': H, 'bis': H, 'tage': [], 't': 0}}}, t_admin)
ok(stand(tok['a3'])['abhaker'] == ['a1', 'a3'], 'Ben auch weg: Cem ist Vertretung')
ok(haken('a3', 't2')['ok'] == [f'{H}|t2'], 'Vertretung Cem darf abhaken')
api('POST', '/api/abw', {'eintraege': {'s1': {'azubi': 'a2', 'art': 'schule', 'von': H, 'bis': H, 'tage': [], 't': int(time.time() * 1000), 'geloescht': True}}}, t_admin)
ok(stand(tok['a3'])['abhaker'] == ['a1', 'a2'], 'Schule von Ben gelöscht: wieder Ben')

with sync_playwright() as pw:
    b = pw.chromium.launch()
    # Ben (Vertretung) sieht den Hinweis und kann abhaken
    p = azubi_seite(b, 'a2'); warte_sync(p)
    ok('Heute nicht da. Vertretung: Ben Beispiel' in p.inner_text('.verantwortlich'), 'Heute zeigt Vertretung')
    ok('Abhaken kann heute nur' not in p.inner_text('#v-heute'), 'Ben bekommt keinen Sperr-Hinweis')
    p.click('#v-heute .task[data-id=t2]')
    ok(p.locator('#dlg[open]').count() == 1, 'Vertretung kann Abhaken-Dialog öffnen')
    p.screenshot(path='test/out/vertretung.png')
    ok(not p.fehler, 'keine JS-Fehler Ben ' + ' | '.join(p.fehler))
    # Cem sieht, wer abhakt, aber nicht warum Anna fehlt
    q = azubi_seite(b, 'a3'); warte_sync(q)
    ok('Abhaken kann heute nur die Vertretung (Ben Beispiel).' in q.inner_text('#v-heute'), 'Cem sieht: nur die Vertretung')
    ok('Krank' not in q.inner_text('#v-heute'), 'Grund der Abwesenheit für Azubis nicht sichtbar')
    # Ausbilder: Vertretung und Feiertag in der Tagesansicht
    a = admin_seite(b); warte_sync(a)
    ok('Vertretung: Ben Beispiel' in a.inner_text('.verantwortlich'), 'Ausbilder sieht Vertretung (eigene Rechnung mit Krankmeldung)')
    a.evaluate("S.tag = '2026-12-25'; render()")
    t = a.inner_text('#v-heute')
    ok('Feiertag: 1. Weihnachtstag' in t, 'Feiertag wird angezeigt')
    ok('Müll entsorgen' not in t and 'Keine Aufgaben an diesem Tag' in t, 'keine wiederkehrenden Aufgaben am Feiertag')
    a.evaluate("S.tag = '2026-12-28'; render()")
    ok('Müll entsorgen' in a.inner_text('#v-heute'), 'am Montag danach wieder da')
    ok(not a.fehler, 'keine JS-Fehler Ausbilder ' + ' | '.join(a.fehler))

    # Neue Version: Hinweis nur, wenn version.txt abweicht
    datei = 'test/out/site/version.txt'; alt = open(datei, encoding='utf-8').read()
    ok(a.locator('#neu-version .banner').count() == 0, 'gleiche Version: kein Hinweis')
    open(datei, 'w', encoding='utf-8').write('neu 99.99.9999\n')
    try:
        a.click('#sync'); a.wait_for_selector('#neu-version .banner', timeout=8000)
        ok('neue Version' in a.inner_text('#neu-version'), 'abweichende Version: Hinweis erscheint')
        a.screenshot(path='test/out/neue-version.png')
        a.click('[data-act=neu-laden]'); a.wait_for_load_state('load'); warte_sync(a)
        ok(a.locator('#v-heute:not(.versteckt)').count() == 1, 'Neu laden lädt die App')
    finally:
        open(datei, 'w', encoding='utf-8').write(alt)
    b.close()
ende()
