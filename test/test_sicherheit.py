# Server-Sicherheit: Anmeldung nötig, Rollen, CORS, Bremse bei falschen Passwörtern, Passwörter nur als Hash
import sqlite3, os
from hilfe import *

t_admin = seed()
t_ben = login('ben.beispiel', 'ben-passwort')['token']

ok(api('GET', '/api/stand')[0] == 401, 'ohne Anmeldung kein Zugriff')
ok(api('GET', '/api/stand', token='erfunden')[0] == 401, 'erfundene Sitzung abgelehnt')
s = stand(t_ben)
ok(api('PUT', '/api/daten', {'daten': s['daten'], 'version': s['version']}, t_ben)[0] == 403, 'Azubi darf Stammdaten nicht ändern')
ok(api('POST', '/api/konto', {'benutzer': 'hacker', 'passwort': 'hacker-passwort', 'azubiId': 'a1'}, t_ben)[0] == 403, 'Azubi darf keine Konten anlegen')
ok(api('POST', '/api/konto-loeschen', {'id': 'x'}, t_ben)[0] == 403, 'Azubi darf keine Konten löschen')

# Benutzerliste fürs Dropdown: nur Name und Anzeige, keine IDs oder Hashes
s, l, _ = api('GET', '/api/benutzer')
ok(s == 200 and all(set(x) == {'benutzer', 'anzeige'} for x in l) and len(l) == 4, 'Benutzerliste enthält nur Name und Anzeige')

# CORS nur für die eigene Website
_, _, h = api('GET', '/api/gesund', origin='http://localhost:8765')
ok(h.get('Access-Control-Allow-Origin') == 'http://localhost:8765', 'eigene Website darf zugreifen')
_, _, h = api('GET', '/api/gesund', origin='https://boese.example.com')
ok('Access-Control-Allow-Origin' not in h, 'fremde Website bekommt keine CORS-Freigabe')

# Abmelden macht die Sitzung ungültig
t2 = login('anna.test', 'anna-passwort')['token']
api('POST', '/api/logout', {}, t2)
ok(api('GET', '/api/stand', token=t2)[0] == 401, 'Sitzung nach Abmelden ungültig')

# Bremse: nach 10 Fehlversuchen 15 Minuten gesperrt
for _ in range(10):
    api('POST', '/api/login', {'benutzer': 'cem.muster', 'passwort': 'falsch'})
ok(api('POST', '/api/login', {'benutzer': 'cem.muster', 'passwort': 'cem-passwort'})[0] == 429, 'nach 10 Fehlversuchen gebremst')

# Passwörter nur als Hash in der Datenbank
db = sqlite3.connect(os.path.join(DBDIR, 'azubi.db'))
hashes = [r[0] for r in db.execute('SELECT hash FROM konten')]
ok(all(h.startswith('scrypt$') for h in hashes) and not any('passwort' in h for h in hashes), 'Passwörter nur als scrypt-Hash')
sitz = [r[0] for r in db.execute('SELECT hash FROM sitzungen')]
ok(t_ben not in sitz and len(sitz[0]) == 64, 'Sitzungen nur als Hash gespeichert')
ok(not os.path.exists(os.path.join(DBDIR, 'einrichtungscode.txt')), 'Einrichtungscode nach Einrichtung gelöscht')
ende()
