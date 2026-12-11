# Admin sieht, was erledigt ist: Heute, Datumswechsel, Verlauf, Überfällig
import time
from playwright.sync_api import sync_playwright
from hilfe import *

reset()
H = heute(); G = tag(-1); T = int(time.time() * 1000)
seed('test/daten', {'daten.json': beispieldaten()})
status = {}
for k, v in {f'{H}|t1': {'e': True, 'von': 'a2', 't': T, 'q': 'a1', 'g': 'tablet'},
             f'{G}|t1': {'e': True, 'von': 'a2', 't': T - 864e5, 'q': 'a1', 'g': 'tablet'},
             f'{G}|t2': {'e': True, 'von': 'a1', 't': T - 864e5, 'q': 'a1', 'g': 'tablet'}}.items():
    status.setdefault(f'status/{k[:7]}.json', {'e': {}})['e'][k] = v
seed('test/daten', status)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = seite(b, 'admin')
    warte_sync(p)
    v = p.inner_text('#v-heute')
    ok('1 von 2' in p.inner_text('.verantwortlich'), 'Heute 1 von 2 erledigt')
    ok('Erledigt von Ben Beispiel um' in v, 'Admin sieht wer und wann')
    ok(p.locator('#v-heute .task.ueber').count() == 1, 'Admin sieht überfällige Aufgabe')
    p.click('[data-act=tag][data-d="-1"]')
    ok('2 von 3' in p.inner_text('.verantwortlich'), 'Vortag: 2 von 3 (Einmal-Aufgabe offen)')
    ok(p.is_visible('text=Zu heute springen'), 'Zurück-zu-heute-Knopf')
    p.click('text=Zu heute springen')
    ok('(heute)' in p.inner_text('#v-heute .datumnav'), 'wieder heute')

    p.click('nav [data-v=verlauf]')
    zeilen = p.locator('#v-verlauf .tag')
    ok(zeilen.count() >= 1, 'Verlauf zeigt Tage')
    heute_zeile = p.locator(f'#v-verlauf .tag[data-tag="{H}"]')
    ok('1 / 2' in heute_zeile.inner_text() and 'teil' in heute_zeile.get_attribute('class'), 'Verlauf heute 1/2 orange')
    p.screenshot(path='test/out/admin-verlauf.png', full_page=True)
    heute_zeile.click()
    ok(p.is_visible('#v-heute'), 'Klick im Verlauf öffnet den Tag')
    # Vorwoche nachladen
    p.click('nav [data-v=verlauf]'); p.click('[data-act=woche][data-d="-7"]')
    ok('KW' in p.inner_text('#v-verlauf .datumnav'), 'Vorwoche anzeigbar')
    ok(not p.fehler, 'keine JS-Fehler ' + ' | '.join(p.fehler))
    b.close()
ende()
