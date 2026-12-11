# Admin-Portal: Azubis mit Konten anlegen, Aufgaben, Wochenplan, Konto sperren und Passwort zurücksetzen
from playwright.sync_api import sync_playwright
from hilfe import *

t_admin = einrichten()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = admin_seite(b)
    warte_sync(p)

    # Azubis mit Konten anlegen
    p.click('nav [data-v=azubis]')
    for name, pwort in [('Anna Test', 'anna-passwort'), ('Ben Beispiel', 'ben-passwort'), ('Cem Muster', 'cem-passwort')]:
        p.click('#v-azubis button.haupt:has-text("Azubi")'); p.fill('#z-name', name)
        p.fill('#z-pw', pwort); p.click('#dlg [data-x=ok]')
        p.wait_for_selector('#dlg', state='hidden')
    ok(p.locator('#v-azubis .liste .eintrag').count() == 3, '3 Azubis angelegt')
    ok('Anmeldename: anna.test' in p.inner_text('#v-azubis'), 'Anmeldename aus dem Namen vorgeschlagen')
    s = stand(t_admin)
    ok(sorted(k['benutzer'] for k in s['konten']) == ['anna.test', 'ausbilder', 'ben.beispiel', 'cem.muster'], 'Konten auf dem Server')
    ok(api('POST', '/api/login', {'benutzer': 'ben.beispiel', 'passwort': 'ben-passwort'})[0] == 200, 'Ben kann sich anmelden')

    # Fehler: Startpasswort zu kurz, doppelter Name
    p.click('#v-azubis button.haupt:has-text("Azubi")'); p.fill('#z-name', 'Dora'); p.fill('#z-pw', 'kurz'); p.click('#dlg [data-x=ok]')
    ok('8 Zeichen' in p.inner_text('#z-fehler'), 'zu kurzes Startpasswort abgelehnt')
    p.fill('#z-benutzer', 'anna.test'); p.fill('#z-pw', 'dora-passwort'); p.click('#dlg [data-x=ok]')
    p.wait_for_function("document.querySelector('#z-fehler').textContent.includes('vergeben')")
    ok(True, 'doppelter Anmeldename abgelehnt')
    p.fill('#z-benutzer', 'dora'); p.click('#dlg [data-x=ok]')
    p.wait_for_selector('#dlg', state='hidden')
    ok(len([a for a in stand(t_admin)['daten']['azubis'] if a['name'] == 'Dora']) == 1, 'nach Fehler kein doppelter Azubi')

    p.click('#v-azubis [data-act=hoch][data-i="2"]')
    namen = p.locator('#v-azubis .liste .eintrag b').all_inner_texts()[:4]
    ok(namen == ['Anna Test', 'Cem Muster', 'Ben Beispiel', 'Dora'], 'Reihenfolge änderbar: ' + str(namen))

    # Aufgaben
    p.click('nav [data-v=aufgaben]')
    p.click('#v-aufgaben button.haupt'); p.click('#dlg [data-x=ok]')
    ok('Titel' in p.inner_text('#a-fehler'), 'Aufgabe ohne Titel abgelehnt')
    p.fill('#a-titel', 'Müll entsorgen'); p.fill('#a-beschr', 'Container hinten am Tor')
    for t in ['Sa', 'So']:
        p.click(f'#dlg .chips label:text-is("{t}")')
    p.select_option('#a-zust', label='Ben Beispiel'); p.click('#dlg [data-x=ok]')
    p.click('#v-aufgaben button.haupt'); p.fill('#a-titel', 'Ölwanne reinigen')
    p.click('#dlg label:has-text("Einmalig")'); p.fill('#a-datum', heute()); p.click('#dlg [data-x=ok]')
    ok(p.locator('#v-aufgaben .eintrag').count() == 2, '2 Aufgaben in der Liste')

    # Wochenplan
    p.click('nav [data-v=plan]')
    ok('Anna Test' in p.locator('#v-plan select').nth(1).locator('option').first.inner_text(), 'Diese Woche automatisch Anna')
    p.locator('#v-plan select').nth(2).select_option(label='Ben Beispiel')
    warte_ok(p)
    d = stand(t_admin)['daten']
    ok([a['name'] for a in d['azubis']] == ['Anna Test', 'Cem Muster', 'Ben Beispiel', 'Dora'], 'Azubis auf dem Server')
    ok(len(d['aufgaben']) == 2 and d['aufgaben'][0]['tage'] == ALLE_TAGE, 'Aufgaben auf dem Server')
    ok(len(d['wochen']) == 1, 'Wochen-Ausnahme gespeichert')
    neu = seite(b); neu.wait_for_selector('select#l-name')
    ok(neu.locator('#l-name option').all_inner_texts() == ['Ausbilder', 'Anna Test', 'Ben Beispiel', 'Cem Muster', 'Dora'], 'Dropdown: Ausbilder zuerst, dann Azubis nach Namen')
    neu.select_option('#l-name', label='Cem Muster'); neu.fill('#l-pw', 'cem-passwort'); neu.click('#v-login button.haupt')
    neu.wait_for_selector('#v-heute:not(.versteckt)')
    ok(neu.locator('nav button').count() == 3, 'Anmeldung über Dropdown klappt')
    p.click('nav [data-v=heute]')
    ok('Anna Test' in p.inner_text('.verantwortlich') and '0 von 2' in p.inner_text('.verantwortlich'), 'Heute: Anna, 0 von 2')
    p.click('#v-heute .task >> nth=0')
    ok(not p.is_visible('#dlg'), 'Ausbilder kann nicht abhaken')
    p.screenshot(path='test/out/admin-heute.png', full_page=True)

    # Ben angemeldet, dann sperrt der Ausbilder das Konto
    ben = azubi_seite(b, 'a2')
    warte_sync(ben)
    ok(ben.locator('nav button').count() == 3, 'Azubi hat 3 Reiter')
    p.click('nav [data-v=azubis]'); p.click('#v-azubis .eintrag:has-text("Ben Beispiel") [data-act=azubi]')
    p.uncheck('#z-login'); p.click('#dlg [data-x=ok]'); p.wait_for_selector('#dlg', state='hidden')
    ok('gesperrt' in p.inner_text('#v-azubis .eintrag:has-text("Ben Beispiel")'), 'Konto als gesperrt angezeigt')
    ben.click('#sync'); ben.wait_for_selector('#l-name')
    ok('neu anmelden' in ben.inner_text('#banner'), 'gesperrtes Konto wird sofort abgemeldet')
    ok(api('POST', '/api/login', {'benutzer': 'ben.beispiel', 'passwort': 'ben-passwort'})[0] == 403, 'gesperrtes Konto kann sich nicht anmelden')
    ok('Ben Beispiel' not in ben.locator('#l-name option').all_inner_texts(), 'gesperrtes Konto fehlt im Dropdown')
    # Entsperren mit neuem Passwort
    p.click('#v-azubis .eintrag:has-text("Ben Beispiel") [data-act=azubi]')
    p.check('#z-login'); p.fill('#z-pw', 'ben-neu-1234'); p.click('#dlg [data-x=ok]'); p.wait_for_selector('#dlg', state='hidden')
    ok(api('POST', '/api/login', {'benutzer': 'ben.beispiel', 'passwort': 'ben-neu-1234'})[0] == 200, 'Passwort zurückgesetzt und entsperrt')

    # Azubi löschen löscht Konto
    p.click('#v-azubis .eintrag:has-text("Dora") [data-act=azubi]'); p.click('#dlg [data-x=del]'); p.click('#dlg [data-x="1"]')
    p.wait_for_timeout(800)
    ok('dora' not in [k['benutzer'] for k in stand(t_admin)['konten']], 'Konto mit Azubi gelöscht')
    for x in (p, ben):
        ok(not x.fehler, 'keine JS-Fehler ' + ' | '.join(x.fehler))
    b.close()
ende()
