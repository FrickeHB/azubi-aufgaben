# Sicherung als .txt herunterladen und wieder einspielen (Fricke-IT-Regel 6 und 8), Server-Sicherung
import json, os
from playwright.sync_api import sync_playwright
from hilfe import *

t_admin = seed()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = admin_seite(b); warte_sync(p)
    p.click('nav [data-v=einst]')
    with p.expect_download() as dl:
        p.click('text=Sicherung herunterladen')
    d = dl.value
    ok(d.suggested_filename.endswith('.txt'), 'Dateiname endet auf .txt: ' + d.suggested_filename)
    pfad = 'test/out/' + d.suggested_filename
    d.save_as(pfad)
    j = json.load(open(pfad, encoding='utf-8'))
    ok(len(j['daten']['azubis']) == 3, 'Sicherung enthält Azubis')

    p.click('nav [data-v=aufgaben]'); p.click('#v-aufgaben .eintrag:has-text("Müll") button')
    p.click('#dlg [data-x=del]'); p.click('#dlg [data-x="1"]'); warte_ok(p)
    ok(len(stand(t_admin)['daten']['aufgaben']) == 2, 'Aufgabe gelöscht')
    p.click('nav [data-v=einst]')
    p.set_input_files('#importdatei', pfad)
    p.click('#dlg [data-x="1"]'); warte_ok(p)
    ok(len(stand(t_admin)['daten']['aufgaben']) == 3, 'Sicherung eingespielt und gespeichert')
    open('test/out/kaputt.txt', 'w').write('kein json')
    p.set_input_files('#importdatei', 'test/out/kaputt.txt')
    p.wait_for_selector('#banner .banner', timeout=3000)
    ok('keine gültige Sicherung' in p.inner_text('#banner'), 'ungültige Datei abgelehnt')
    ok(not p.fehler, 'keine JS-Fehler ' + ' | '.join(p.fehler))
    b.close()
ok(any(f.startswith('azubi-') and f.endswith('.db') for f in os.listdir(os.path.join(DBDIR, 'sicherung'))), 'Server legt tägliche Datenbank-Sicherung an')
ende()
