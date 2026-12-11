# Konflikt: zwei Admin-Geräte ändern gleichzeitig die Stammdaten
import json
from playwright.sync_api import sync_playwright
from hilfe import *

reset()
seed('test/daten', {'daten.json': beispieldaten()})
with sync_playwright() as pw:
    b = pw.chromium.launch()
    a = seite(b, 'admin'); warte_sync(a)
    c = seite(b, 'admin'); warte_sync(c)
    # Gerät C geht vom Netz, Gerät A ändert
    c.context.route(MOCK + '/**', lambda r: r.abort())
    a.click('nav [data-v=azubis]'); a.click('#v-azubis button.haupt'); a.fill('#z-name', 'Dora Neu'); a.click('#dlg [data-x=ok]')
    a.wait_for_function("document.querySelector('#sync').className === 'ok'")
    c.click('nav [data-v=azubis]'); c.click('#v-azubis button.haupt'); c.fill('#z-name', 'Emil Anders'); c.click('#dlg [data-x=ok]')
    c.context.unroute(MOCK + '/**')
    c.click('#sync'); warte_sync(c)
    ok(c.is_visible('text=Auf GitHub liegt ein anderer Stand'), 'Konflikt-Banner erscheint')
    ok('Emil' not in zustand()['test/daten']['daten.json'], 'nichts überschrieben')
    c.screenshot(path='test/out/konflikt.png')
    c.click('[data-act=konflikt-github]'); warte_sync(c)
    ok('Dora Neu' in c.inner_text('#v-azubis') and 'Emil' not in c.inner_text('#v-azubis'), 'GitHub-Stand übernommen')

    # Zweiter Konflikt, diesmal Gerät hochladen
    c.context.route(MOCK + '/**', lambda r: r.abort())
    a.click('#v-azubis .eintrag:has-text("Dora") [data-act=azubi]'); a.fill('#z-name', 'Dora Geändert'); a.click('#dlg [data-x=ok]')
    a.wait_for_function("document.querySelector('#sync').className === 'ok'")
    c.click('#v-azubis button.haupt'); c.fill('#z-name', 'Emil Anders'); c.click('#dlg [data-x=ok]')
    c.context.unroute(MOCK + '/**')
    c.click('#sync'); warte_sync(c)
    c.click('[data-act=konflikt-geraet]')
    c.wait_for_function("document.querySelector('#sync').className === 'ok'")
    d = json.loads(zustand()['test/daten']['daten.json'])
    namen = [x['name'] for x in d['azubis']]
    ok('Emil Anders' in namen and 'Dora Neu' in namen, 'Gerätestand hochgeladen: ' + str(namen))
    ok(not c.is_visible('#banner .banner'), 'Banner weg')
    ok(not a.fehler and not c.fehler, 'keine JS-Fehler ' + ' | '.join(a.fehler + c.fehler))
    b.close()
ende()
