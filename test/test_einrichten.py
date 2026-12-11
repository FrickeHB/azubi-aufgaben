# Ausbilder-Konto mit Einrichtungscode anlegen, An- und Abmelden, falsches Passwort
from playwright.sync_api import sync_playwright
from hilfe import *

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = seite(b)
    p.wait_for_selector('#l-code')
    ok('Ausbilder-Konto einrichten' in p.inner_text('#v-login'), 'frischer Server zeigt Einrichtung')
    p.fill('#l-code', 'falsch'); p.fill('#l-name', 'ausbilder'); p.fill('#l-pw', 'ausbilder-passwort'); p.fill('#l-pw2', 'ausbilder-passwort')
    p.click('#v-login button.haupt')
    p.wait_for_function("document.querySelector('#l-fehler').textContent.includes('Einrichtungscode')")
    ok(True, 'falscher Einrichtungscode abgelehnt')
    p.fill('#l-code', code()); p.fill('#l-pw2', 'anders-passwort'); p.click('#v-login button.haupt')
    ok('stimmen nicht' in p.inner_text('#l-fehler'), 'Passwort-Wiederholung geprüft')
    p.fill('#l-pw', 'kurz'); p.fill('#l-pw2', 'kurz'); p.click('#v-login button.haupt')
    p.wait_for_function("document.querySelector('#l-fehler').textContent.includes('10 Zeichen')")
    ok(True, 'zu kurzes Ausbilder-Passwort abgelehnt')
    p.fill('#l-pw', 'ausbilder-passwort'); p.fill('#l-pw2', 'ausbilder-passwort'); p.click('#v-login button.haupt')
    p.wait_for_selector('#v-heute:not(.versteckt)'); warte_sync(p)
    ok(p.locator('nav button').count() == 6, 'Ausbilder angemeldet, 6 Reiter')
    ok(api('GET', '/api/gesund')[1]['einrichtung'] is False, 'Einrichtung danach gesperrt')
    s, j, _ = api('POST', '/api/einrichten', {'code': 'x', 'benutzer': 'zweiter', 'passwort': 'zweiter-passwort'})
    ok(s == 409, 'zweites Einrichten nicht möglich')

    # Abmelden und wieder anmelden
    p.click('nav [data-v=einst]'); p.click('[data-act=abmelden]'); p.click('#dlg [data-x="1"]')
    p.wait_for_selector('#l-name')
    ok(p.locator('#l-code').count() == 0 and p.evaluate('localStorage.getItem("sitzung")') is None, 'abgemeldet, Sitzung gelöscht')
    p.fill('#l-name', 'ausbilder'); p.fill('#l-pw', 'falsches-passwort'); p.press('#l-pw', 'Enter')
    p.wait_for_function("document.querySelector('#l-fehler').textContent.includes('falsch')")
    ok(True, 'falsches Passwort abgelehnt')
    p.fill('#l-pw', 'ausbilder-passwort'); p.press('#l-pw', 'Enter')
    p.wait_for_selector('#v-heute:not(.versteckt)')
    ok(True, 'Anmelden mit Enter-Taste')
    p.screenshot(path='test/out/login.png')

    # Passwort ändern
    p.click('nav [data-v=einst]')
    p.fill('#p-alt', 'ausbilder-passwort'); p.fill('#p-neu', 'neues-ausbilder-pw'); p.fill('#p-neu2', 'neues-ausbilder-pw')
    p.click('[data-act=passwort]')
    p.wait_for_function("document.querySelector('#p-meldung').textContent.includes('geändert')")
    ok(api('POST', '/api/login', {'benutzer': 'ausbilder', 'passwort': 'neues-ausbilder-pw'})[0] == 200, 'neues Passwort gilt')
    ok(api('POST', '/api/login', {'benutzer': 'ausbilder', 'passwort': 'ausbilder-passwort'})[0] == 401, 'altes Passwort ungültig')
    ok(not p.fehler, 'keine JS-Fehler ' + ' | '.join(p.fehler))
    b.close()
ende()
