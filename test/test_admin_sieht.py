# Ausbilder sieht, was erledigt ist: Heute, Datumswechsel, Verlauf, Überfällig
from playwright.sync_api import sync_playwright
from hilfe import *

H = heute(); G = tag(-1)
t_admin = seed()
t_anna = login('anna.test', 'anna-passwort')['token']
s, j, _ = api('POST', '/api/status', {'eintraege': {
    f'{H}|t1': {'e': True, 'von': 'a2', 't': 0},
    f'{G}|t1': {'e': True, 'von': 'a2', 't': 0},
    f'{G}|t2': {'e': True, 'von': 'a1', 't': 0}}}, t_anna)
assert len(j['ok']) == 3, j

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = admin_seite(b); warte_sync(p)
    ok('1 von 2' in p.inner_text('.verantwortlich'), 'Heute 1 von 2 erledigt')
    ok('Erledigt von Ben Beispiel um' in p.inner_text('#v-heute'), 'Ausbilder sieht wer und wann')
    ok(p.locator('#v-heute .task.ueber').count() == 1, 'Ausbilder sieht überfällige Aufgabe')
    p.click('[data-act=tag][data-d="-1"]')
    ok('2 von 3' in p.inner_text('.verantwortlich'), 'Vortag: 2 von 3 (Einmal-Aufgabe offen)')
    p.click('text=Zu heute springen')
    ok('(heute)' in p.inner_text('#v-heute .datumnav'), 'wieder heute')

    p.click('nav [data-v=verlauf]')
    z = p.locator(f'#v-verlauf .tag[data-tag="{H}"]')
    ok('1 / 2' in z.inner_text() and 'teil' in z.get_attribute('class'), 'Verlauf heute 1/2 orange')
    p.screenshot(path='test/out/admin-verlauf.png', full_page=True)
    z.click()
    ok(p.is_visible('#v-heute'), 'Klick im Verlauf öffnet den Tag')
    p.click('nav [data-v=verlauf]'); p.click('[data-act=woche][data-d="-7"]')
    ok('KW' in p.inner_text('#v-verlauf .datumnav'), 'Vorwoche anzeigbar')

    # neuer Haken erscheint beim nächsten Abgleich
    api('POST', '/api/status', {'eintraege': {f'{H}|t2': {'e': True, 'von': 'a3', 't': 0}}}, t_anna)
    p.click('nav [data-v=heute]'); p.click('#sync'); warte_ok(p)
    ok('2 von 2' in p.inner_text('.verantwortlich'), 'neuer Haken nach Abgleich sichtbar')
    ok(not p.fehler, 'keine JS-Fehler ' + ' | '.join(p.fehler))
    b.close()
ende()
