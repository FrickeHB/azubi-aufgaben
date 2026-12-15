# Sitzung verlängert sich bei jeder Benutzung auf 180 Tage, abgelaufene bleibt ungültig
import sqlite3, hashlib, time
from hilfe import *

seed()
t = login('anna.test', 'anna-passwort')['token']
h = hashlib.sha256(t.encode()).hexdigest()
db = sqlite3.connect(os.path.join(DBDIR, 'azubi.db'))
TAG = 864e5
ablauf = lambda: db.execute('SELECT ablauf FROM sitzungen WHERE hash = ?', (h,)).fetchone()[0]
jetzt = lambda: time.time() * 1000

ok(abs(ablauf() - (jetzt() + 180 * TAG)) < 60e3, 'neue Sitzung gilt 180 Tage')

# kurz vor Ablauf benutzt: wieder 180 Tage
db.execute('UPDATE sitzungen SET ablauf = ? WHERE hash = ?', (jetzt() + 2 * TAG, h)); db.commit()
ok(api('GET', '/api/stand', token=t)[0] == 200, 'Sitzung kurz vor Ablauf noch gültig')
ok(abs(ablauf() - (jetzt() + 180 * TAG)) < 60e3, 'Benutzung verlängert auf 180 Tage')

# mehrfach am selben Tag: kein neues Speichern nötig
vorher = ablauf()
api('GET', '/api/stand', token=t)
ok(ablauf() == vorher, 'innerhalb eines Tages nicht erneut gespeichert')

# abgelaufen: ungültig, auch durch Benutzung nicht wiederbelebt
db.execute('UPDATE sitzungen SET ablauf = ? WHERE hash = ?', (jetzt() - 1000, h)); db.commit()
ok(api('GET', '/api/stand', token=t)[0] == 401, 'abgelaufene Sitzung abgelehnt')
ok(ablauf() < jetzt(), 'abgelaufene Sitzung nicht verlängert')
ende()
