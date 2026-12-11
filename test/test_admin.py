# Admin-Portal: Azubis anlegen, Aufgaben anlegen/bearbeiten, Wochenplan, Upload nach GitHub
import json
from playwright.sync_api import sync_playwright
from hilfe import *

reset()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = seite(b, 'admin')
    warte_sync(p)

    # Azubis anlegen
    p.click('nav [data-v=azubis]')
    for name in ['Anna Test', 'Ben Beispiel', 'Cem Muster']:
        p.click('#v-azubis button.haupt'); p.fill('#z-name', name); p.click('#dlg [data-x=ok]')
    ok(p.locator('#v-azubis .eintrag').count() == 3, '3 Azubis angelegt')
    p.click('#v-azubis [data-act=hoch][data-i="2"]')  # Cem nach oben auf Platz 2
    namen = p.locator('#v-azubis .eintrag b').all_inner_texts()
    ok(namen == ['Anna Test', 'Cem Muster', 'Ben Beispiel'], 'Reihenfolge änderbar: ' + str(namen))

    # Leerer Titel wird abgelehnt
    p.click('nav [data-v=aufgaben]')
    p.click('#v-aufgaben button.haupt'); p.click('#dlg [data-x=ok]')
    ok('Titel' in p.inner_text('#a-fehler'), 'Aufgabe ohne Titel abgelehnt')
    # Tägliche Aufgabe, alle Tage, Ben zugewiesen
    p.fill('#a-titel', 'Müll entsorgen'); p.fill('#a-beschr', 'Container hinten am Tor')
    for t in ['Sa', 'So']:
        p.click(f'#dlg .chips label:text-is("{t}")')
    p.select_option('#a-zust', label='Ben Beispiel')
    p.click('#dlg [data-x=ok]')
    # Einmalige Aufgabe für heute
    p.click('#v-aufgaben button.haupt'); p.fill('#a-titel', 'Ölwanne reinigen')
    p.click('#dlg label:has-text("Einmalig")')
    ok(p.is_visible('#a-datum') and not p.is_visible('#a-tage-box'), 'Einmalig zeigt Datum statt Wochentage')
    p.fill('#a-datum', heute())
    p.click('#dlg [data-x=ok]')
    ok(p.locator('#v-aufgaben .eintrag').count() == 2, '2 Aufgaben in der Liste')

    # Bearbeiten
    p.click('#v-aufgaben .eintrag:has-text("Müll") button')
    p.fill('#a-titel', 'Müll entsorgen (Restmüll)'); p.click('#dlg [data-x=ok]')
    ok('Restmüll' in p.inner_text('#v-aufgaben'), 'Aufgabe bearbeitet')

    # Wochenplan: automatisch Anna diese Woche, nächste Woche Ben fest eintragen
    p.click('nav [data-v=plan]')
    sel = p.locator('#v-plan select').nth(1)
    ok('Anna Test' in sel.locator('option').first.inner_text(), 'Diese Woche automatisch Anna')
    ok('Cem Muster' in p.locator('#v-plan select').nth(2).locator('option').first.inner_text(), 'Nächste Woche automatisch Cem')
    p.locator('#v-plan select').nth(2).select_option(label='Ben Beispiel')

    warte_sync(p)
    p.wait_for_function("document.querySelector('#sync').className === 'ok'")
    d = json.loads(zustand()['test/daten']['daten.json'])
    ok([a['name'] for a in d['azubis']] == ['Anna Test', 'Cem Muster', 'Ben Beispiel'], 'Azubis in daten.json')
    ok(len(d['aufgaben']) == 2 and d['aufgaben'][0]['tage'] == [1, 2, 3, 4, 5, 6, 7], 'Aufgaben mit Tagen in daten.json')
    ok(d['aufgaben'][0]['zustaendig'] == d['azubis'][2]['id'], 'Zuständigkeit gespeichert')
    ok(len(d['wochen']) == 1 and list(d['wochen'].values())[0] == d['azubis'][2]['id'], 'Wochen-Ausnahme gespeichert')

    # Heute-Ansicht
    p.click('nav [data-v=heute]')
    ok('Anna Test' in p.inner_text('.verantwortlich') and '0 von 2' in p.inner_text('.verantwortlich'), 'Heute: Anna, 0 von 2')
    ok('Ben Beispiel' in p.inner_text('#v-heute'), 'Zuständiger wird angezeigt')
    p.screenshot(path='test/out/admin-heute.png', full_page=True)
    p.click('nav [data-v=aufgaben]'); p.screenshot(path='test/out/admin-aufgaben.png', full_page=True)
    p.click('nav [data-v=plan]'); p.screenshot(path='test/out/admin-plan.png', full_page=True)

    # Nach Neuladen bleibt alles da (IndexedDB) und Admin kann nicht abhaken
    p.reload(); warte_sync(p)
    p.click('#v-heute .task >> nth=0')
    ok(not p.is_visible('#dlg'), 'Admin kann nicht abhaken')

    # Löschen mit Rückfrage
    p.click('nav [data-v=aufgaben]')
    p.click('#v-aufgaben .eintrag:has-text("Ölwanne") button')
    p.click('#dlg [data-x=del]'); p.click('#dlg [data-x="1"]')
    ok(p.locator('#v-aufgaben .eintrag').count() == 1, 'Aufgabe gelöscht')
    ok(not p.fehler, 'keine JS-Fehler ' + ' | '.join(p.fehler))
    b.close()
ende()
