# Einrichten eines Geräts: Rolle wählen, Repo und Token, Fehlermeldungen
from playwright.sync_api import sync_playwright
from hilfe import *

reset()
seed('test/daten', {'daten.json': beispieldaten()})
with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(service_workers='block')
    ctx.add_init_script(f'localStorage.setItem("gh_api", "{MOCK}")')
    p = ctx.new_page(); fehler = []
    p.on('pageerror', lambda e: fehler.append(str(e)))
    p.goto(APP)
    ok(p.is_visible('#v-setup'), 'Einrichtung erscheint ohne Anmeldung')
    p.click('#v-setup button.haupt')
    ok('wer das Gerät nutzt' in p.inner_text('#setup-fehler'), 'Rolle muss gewählt werden')
    p.click('[data-r=admin]')
    p.fill('#s-repo', 'test/daten'); p.fill('#s-token', 'falsch')
    p.click('#v-setup button.haupt')
    p.wait_for_function("document.querySelector('#setup-fehler').textContent.includes('fehlgeschlagen')")
    ok('Token ungültig' in p.inner_text('#setup-fehler'), 'falscher Token wird gemeldet')
    p.fill('#s-token', 'admin')
    p.click('#v-setup button.haupt')
    p.wait_for_selector('#v-heute:not(.versteckt)')
    warte_sync(p)
    ok('Anna Test' in p.inner_text('.verantwortlich'), 'Admin sieht Wochenverantwortliche nach Anmeldung')
    ok(p.locator('nav button').count() == 6, 'Admin hat 6 Reiter')
    ok(p.evaluate('localStorage.getItem("gh_token")') == 'admin', 'Token nur im localStorage')

    # Handy einrichten: landet in Einstellungen zur Auswahl der Person
    ctx2 = b.new_context(service_workers='block')
    ctx2.add_init_script(f'localStorage.setItem("gh_api", "{MOCK}")')
    h = ctx2.new_page(); h.on('pageerror', lambda e: fehler.append(str(e)))
    h.goto(APP)
    h.click('[data-r=handy]'); h.fill('#s-repo', 'test/daten'); h.fill('#s-token', 'azubi')
    h.click('#v-setup button.haupt')
    h.wait_for_selector('#v-einst:not(.versteckt)')
    warte_sync(h)
    h.select_option('#ich', 'a2')
    ok(h.evaluate('localStorage.getItem("ich")') == 'a2', 'Handy merkt sich Besitzer')
    ok(h.locator('nav button').count() == 2, 'Azubi-Handy hat nur 2 Reiter')
    ok(not fehler, 'keine JS-Fehler ' + ' | '.join(fehler))
    b.close()
ende()
