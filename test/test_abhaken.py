# Abhaken: nur der Wochenverantwortliche am eigenen Handy, Server prüft das, offline, Rückgängig
from playwright.sync_api import sync_playwright
from hilfe import *

H = heute()
t_admin = seed()
with sync_playwright() as pw:
    b = pw.chromium.launch()

    # --- Anna ist diese Woche verantwortlich ---
    anna = azubi_seite(b, 'a1'); warte_sync(anna)
    ok('Anna Test' in anna.inner_text('.verantwortlich'), 'Anna sieht sich als Wochenverantwortliche')
    ok(anna.locator('nav button').count() == 3, 'Azubi: Heute, Abwesend, Einstellungen')
    ok(anna.locator('#v-heute .task.ueber').count() == 1, 'überfällige Einmal-Aufgabe von gestern')
    anna.click('#v-heute .task:has-text("Müll")')
    ok(anna.locator('#dlg [data-z=a2].an').count() == 1, 'Dialog mit zuständigem Ben vorbelegt')
    anna.click('#dlg [data-z=a3]'); anna.click('#dlg [data-x=ok]')
    ok(anna.locator('#v-heute .task.ok').count() == 1, 'sofort als erledigt angezeigt')
    warte_ok(anna)
    e = stand(t_admin)['status'].get(f'{H}|t1', {})
    ok(e.get('e') is True and e.get('von') == 'a3' and e.get('q') == 'a1' and e.get('g') == 'konto:anna.test', 'Server: erledigt von Cem, quittiert von Annas Konto')
    ok('Erledigt von Cem Muster um' in anna.inner_text('#v-heute'), 'Anzeige mit Name und Uhrzeit')
    anna.screenshot(path='test/out/azubi-heute.png', full_page=True)

    anna.click('#v-heute .task:has-text("fegen")')
    ok(anna.is_disabled('#dlg [data-x=ok]'), 'ohne Auswahl nicht bestätigbar')
    anna.click('#dlg [data-z=a1]'); anna.click('#dlg [data-x=ok]'); warte_ok(anna)
    anna.click('#v-heute .task:has-text("fegen")'); anna.click('#dlg [data-x=weg]'); warte_ok(anna)
    ok(stand(t_admin)['status'].get(f'{H}|t2', {}).get('e') is False, 'Haken entfernt')

    # Offline abhaken, später nachholen
    offline(anna)
    anna.click('#v-heute .task:has-text("Reifenlager")'); anna.click('#dlg [data-x=ok]')
    anna.wait_for_function("document.querySelector('#sync span').textContent.includes('Offline')")
    anna.reload(); anna.wait_for_selector('#v-heute .task')
    ok(anna.locator('#v-heute .task.ueber').count() == 0, 'offline-Haken überlebt Neuladen')
    offline(anna, False)
    anna.evaluate("dispatchEvent(new Event('online'))"); warte_ok(anna)
    ok(stand(t_admin)['status'].get(f'{tag(-1)}|t3', {}).get('e') is True, 'offline-Haken nachgeholt')

    # --- Ben ist nicht verantwortlich ---
    ben = azubi_seite(b, 'a2'); warte_sync(ben)
    ok('nur der Wochenverantwortliche' in ben.inner_text('#v-heute'), 'Ben bekommt Hinweis')
    ben.click('#v-heute .task:has-text("fegen")')
    ok(not ben.is_visible('#dlg'), 'Ben kann in der App nicht abhaken')
    # Ben versucht es an der App vorbei direkt beim Server
    t_ben = login('ben.beispiel', 'ben-passwort')['token']
    s, j, _ = api('POST', '/api/status', {'eintraege': {f'{H}|t2': {'e': True, 'von': 'a2', 't': 0}}}, t_ben)
    ok(s == 200 and j['abgelehnt'] == [f'{H}|t2'], 'Server lehnt Haken von Ben ab')
    ok(stand(t_admin)['status'].get(f'{H}|t2', {}).get('e') is False, 'Status unverändert')
    t_anna = login('anna.test', 'anna-passwort')['token']
    s, j, _ = api('POST', '/api/status', {'eintraege': {f'{tag(1)}|t2': {'e': True, 'von': 'a1', 't': 0}, f'{H}|gibtsnicht': {'e': True, 'von': 'a1', 't': 0}}}, t_anna)
    ok(len(j['abgelehnt']) == 2, 'Server lehnt Zukunft und unbekannte Aufgabe ab')
    s, j, _ = api('POST', '/api/status', {'eintraege': {f'{H}|t2': {'e': True, 'von': 'a1', 't': 0}}}, t_admin)
    ok(s == 403, 'Ausbilder darf nicht abhaken')

    # Wenn der Ausbilder Ben für diese Woche einträgt, darf Ben
    d = stand(t_admin); d['daten']['wochen'][montag()] = 'a2'
    api('PUT', '/api/daten', {'daten': d['daten'], 'version': d['version']}, t_admin)
    ben.click('#sync'); warte_sync(ben)
    ben.click('#v-heute .task:has-text("fegen")'); ben.click('#dlg [data-z=a2]'); ben.click('#dlg [data-x=ok]'); warte_ok(ben)
    ok(stand(t_admin)['status'][f'{H}|t2']['von'] == 'a2', 'Ben hakt als neuer Wochenverantwortlicher ab')
    anna.click('#sync'); warte_sync(anna)
    ok('nur der Wochenverantwortliche' in anna.inner_text('#v-heute'), 'Anna jetzt nicht mehr berechtigt')

    # Abgelehnter Haken wird gemeldet und verworfen
    anna.evaluate("setzeHaken(heute(), 't1', false, null)")  # an der Oberfläche vorbei
    anna.wait_for_selector('#banner .banner')
    ok('abgelehnt' in anna.inner_text('#banner'), 'Ablehnung wird angezeigt')
    ok(anna.evaluate('Object.keys(S.pending).length') == 0, 'abgelehnter Haken aus der Warteschlange entfernt')
    ok(stand(t_admin)['status'][f'{H}|t1']['e'] is True, 'Haken auf dem Server unverändert')

    for x in (anna, ben):
        ok(not x.fehler, 'keine JS-Fehler ' + ' | '.join(x.fehler))
    b.close()
ende()
