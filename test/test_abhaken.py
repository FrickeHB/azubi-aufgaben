# Abhaken: Tablet, Handy (nur Wochenverantwortlicher), Rückgängig, 422, offline, getrenntes Status-Repo
from playwright.sync_api import sync_playwright
from hilfe import *

reset()
seed('test/daten', {'daten.json': beispieldaten()})
H = heute()
with sync_playwright() as pw:
    b = pw.chromium.launch()

    # --- Werkstatt-Tablet ---
    t = seite(b, 'tablet', token='azubi')
    warte_sync(t)
    ok('Anna Test' in t.inner_text('.verantwortlich'), 'Tablet zeigt Wochenverantwortliche')
    ok(t.locator('nav button').count() == 3, 'Tablet ohne Admin-Reiter (Heute, Abwesend, Einstellungen)')
    ok(t.locator('#v-heute .task.ueber').count() == 1 and 'Überfällig' in t.inner_text('#v-heute'), 'überfällige Einmal-Aufgabe von gestern')
    t.click('#v-heute .task:has-text("Müll")')
    ok(t.is_visible('#dlg') and t.locator('#dlg [data-z=a2].an').count() == 1, 'Dialog mit zuständigem Ben vorbelegt')
    t.click('#dlg [data-z=a3]'); t.click('#dlg [data-x=ok]')
    ok(t.locator('#v-heute .task.ok').count() == 1, 'sofort als erledigt angezeigt')
    warte_sync(t)
    e = status_von()
    ein = e.get(f'{H}|t1', {})
    ok(ein.get('e') is True and ein.get('von') == 'a3' and ein.get('q') == 'a1', 'Status auf GitHub: erledigt von Cem, quittiert Anna')
    ok(isinstance(ein.get('t'), int) and ein['t'] > 0, 'Uhrzeit gespeichert')
    ok('Erledigt von Cem Muster um' in t.inner_text('#v-heute'), 'Anzeige mit Name und Uhrzeit')
    t.screenshot(path='test/out/tablet-heute.png', full_page=True)

    # Ohne zuständigen Azubi ist "Erledigt" erst nach Auswahl aktiv
    t.click('#v-heute .task:has-text("fegen")')
    ok(t.is_disabled('#dlg [data-x=ok]'), 'ohne Auswahl nicht bestätigbar')
    t.click('#dlg [data-z=a1]'); t.click('#dlg [data-x=ok]')
    # 422 beim Hochladen wird wiederholt
    mock('/_next422', {'n': 1})
    warte_sync(t)
    ok(status_von().get(f'{H}|t2', {}).get('von') == 'a1', '422 abgefangen, Eintrag trotzdem hochgeladen')

    # Rückgängig
    t.click('#v-heute .task:has-text("fegen")'); t.click('#dlg [data-x=weg]')
    warte_sync(t)
    ok(status_von().get(f'{H}|t2', {}).get('e') is False, 'Haken entfernt')

    # Offline abhaken, später nachholen
    t.context.route(MOCK + '/**', lambda r: r.abort())
    t.click('#v-heute .task:has-text("Reifenlager")'); t.click('#dlg [data-x=ok]')
    t.wait_for_function("document.querySelector('#sync span').textContent.includes('Offline')")
    ok(t.locator('#v-heute .task.ueber').count() == 0, 'offline sofort als erledigt angezeigt')
    t.reload(); t.wait_for_selector('#v-heute .task')
    ok(t.locator('#v-heute .task:has-text("Reifenlager")').count() == 0 and t.evaluate("indexedDB !== undefined"), 'offline-Haken überlebt Neuladen')
    t.context.unroute(MOCK + '/**')
    t.evaluate("dispatchEvent(new Event('online'))")
    warte_sync(t)
    s = zustand()['test/daten']
    gestern = tag(-1)
    import json as _j
    ok(_j.loads(s[f'status/{gestern[:7]}.json'])['e'].get(f'{gestern}|t3', {}).get('e') is True, 'offline-Haken nachgeholt')

    # --- Handys ---
    ben = seite(b, 'handy', token='azubi', ich='a2')
    warte_sync(ben)
    ok('nur der Wochenverantwortliche' in ben.inner_text('#v-heute'), 'Ben (nicht verantwortlich) bekommt Hinweis')
    ben.click('#v-heute .task:has-text("fegen")')
    ok(not ben.is_visible('#dlg'), 'Ben kann nicht abhaken')
    ok(ben.locator('#v-heute .task.meins').count() == 0, 'erledigte eigene Aufgabe nicht als offen markiert')
    anna = seite(b, 'handy', token='azubi', ich='a1')
    warte_sync(anna)
    anna.click('#v-heute .task:has-text("fegen")'); anna.click('#dlg [data-z=a2]'); anna.click('#dlg [data-x=ok]')
    warte_sync(anna)
    ein = status_von().get(f'{H}|t2', {})
    ok(ein.get('e') is True and ein.get('g') == 'handy:a1', 'Anna hakt am Handy ab')
    # Tablet bekommt den Stand beim nächsten Abgleich
    t.click('#sync'); warte_sync(t)
    ok(t.locator('#v-heute .task.ok').count() == 2, 'Tablet sieht Annas Haken')
    ok(t.locator('#v-heute .task.ok:has-text("Müll")').count() == 1, 'früherer Haken nicht überschrieben')

    # --- Getrenntes Status-Repo, Azubi-Token darf Stammdaten nur lesen ---
    mock('/_perm', {'azubi': {'test/daten': 'r', 'test/status': 'rw'}})
    t2 = seite(b, 'tablet', token='azubi', status_repo='test/status')
    warte_sync(t2)
    t2.click('#v-heute .task:has-text("Müll")'); t2.click('#dlg [data-x=ok]')
    warte_sync(t2)
    ok(status_von('test/status').get(f'{H}|t1', {}).get('von') == 'a2', 'Status-Repo getrennt beschreibbar')
    ad = seite(b, 'admin', token='azubi')
    warte_sync(ad)
    ad.click('nav [data-v=azubis]'); ad.click('#v-azubis button.haupt'); ad.fill('#z-name', 'Eindringling'); ad.click('#dlg [data-x=ok]')
    warte_sync(ad)
    ok('Kein Zugriff' in ad.inner_text('#sync'), 'Azubi-Token kann Stammdaten nicht ändern')
    ok('Eindringling' not in zustand()['test/daten']['daten.json'], 'daten.json unverändert')

    for x in (t, ben, anna, t2, ad):
        ok(not x.fehler, 'keine JS-Fehler ' + ' | '.join(x.fehler))
    b.close()
ende()
