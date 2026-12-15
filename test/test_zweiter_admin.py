# Zweites Ausbilder-Konto per admin-anlegen.js: Anmeldung, volle Rechte, Dropdown-Anzeige
import subprocess
from playwright.sync_api import sync_playwright
from hilfe import *

t_admin = seed()
DB = os.path.join(DBDIR, 'azubi.db')


def anlegen(name, pw):
    return subprocess.run(['node', '--disable-warning=ExperimentalWarning', 'server/admin-anlegen.js', name],
                          input=pw, capture_output=True, text=True, env={**os.environ, 'DB': DB})


ok(anlegen('Chef', 'kurz').returncode == 1, 'zu kurzes Passwort abgelehnt')
ok(anlegen('ausbilder', 'irgendein-passwort').returncode == 1, 'vergebener Name abgelehnt')
r = anlegen('Chef', 'chef-passwort-123\n')
ok(r.returncode == 0, 'Konto angelegt ' + r.stderr)
s, j, _ = api('POST', '/api/login', {'benutzer': 'Chef', 'passwort': 'chef-passwort-123'})
ok(s == 200 and j['konto']['rolle'] == 'admin', 'Anmeldung als admin')
t_chef = j['token']

st = stand(t_chef)
ok('krank' in st and 'konten' in st, 'sieht Krankmeldungen und Konten')
s, j, _ = api('PUT', '/api/daten', {'daten': {**beispieldaten(), 'wochen': {montag(): 'a3'}}, 'version': st['version']}, t_chef)
ok(s == 200, 'darf Stammdaten speichern')
ok(api('POST', '/api/konto', {'benutzer': 'neu.test', 'passwort': 'neu-passwort', 'id': None, 'azubiId': 'a1'}, t_chef)[0] == 409, 'Kontoverwaltung erreichbar (Anna hat schon ein Konto)')
ok(api('POST', '/api/status', {'eintraege': {f'{heute()}|t1': {'e': True, 'von': 'a1', 't': 0}}}, t_chef)[0] == 403, 'hakt nicht ab, wie der Ausbilder')
ok(api('POST', '/api/login', {'benutzer': 'ausbilder', 'passwort': ADMIN[1]})[0] == 200, 'bisheriger Ausbilder unverändert')

l = api('GET', '/api/benutzer')[1]
ok([x['anzeige'] for x in l][:2] == ['Ausbilder (ausbilder)', 'Ausbilder (Chef)'], 'Dropdown unterscheidet beide Ausbilder')

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = seite(b, 'Chef', 'chef-passwort-123'); warte_sync(p)
    ok(p.locator('nav button').count() == 6, 'App: 6 Reiter wie beim Ausbilder')
    ok(not p.fehler, 'keine JS-Fehler ' + ' | '.join(p.fehler))
    b.close()
ende()
