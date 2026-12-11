# Sicherung als .txt herunterladen und wieder einspielen (Fricke-IT-Regel 6 und 8)
import json
from playwright.sync_api import sync_playwright
from hilfe import *

reset()
seed('test/daten', {'daten.json': beispieldaten()})
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = seite(b, 'admin'); warte_sync(p)
    p.click('nav [data-v=einst]')
    with p.expect_download() as dl:
        p.click('text=Sicherung herunterladen')
    d = dl.value
    ok(d.suggested_filename.endswith('.txt'), 'Dateiname endet auf .txt: ' + d.suggested_filename)
    pfad = 'test/out/' + d.suggested_filename
    d.save_as(pfad)
    j = json.load(open(pfad, encoding='utf-8'))
    ok(len(j['daten']['azubis']) == 3, 'Sicherung enthält Azubis')

    # Daten ändern, dann Sicherung zurückspielen
    p.click('nav [data-v=azubis]'); p.click('#v-azubis .eintrag:has-text("Anna") [data-act=azubi]')
    p.click('#dlg [data-x=del]'); p.click('#dlg [data-x="1"]')
    ok(p.locator('#v-azubis .eintrag').count() == 2, 'Azubi gelöscht')
    p.click('nav [data-v=einst]')
    p.set_input_files('#importdatei', pfad)
    p.click('#dlg [data-x="1"]')
    p.wait_for_function("document.querySelector('#sync').className === 'ok'")
    ok(len(json.loads(zustand()['test/daten']['daten.json'])['azubis']) == 3, 'Sicherung eingespielt und hochgeladen')
    # Ungültige Datei
    open('test/out/kaputt.txt', 'w').write('kein json')
    p.set_input_files('#importdatei', 'test/out/kaputt.txt')
    p.wait_for_selector('#banner .banner', timeout=3000)
    ok('keine gültige Sicherung' in p.inner_text('#banner'), 'ungültige Datei abgelehnt')
    ok(not p.fehler, 'keine JS-Fehler ' + ' | '.join(p.fehler))
    b.close()
ende()
