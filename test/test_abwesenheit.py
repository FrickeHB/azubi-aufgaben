# Abwesenheiten: Ausbilder trägt Schule/Urlaub/Krank ein, Azubis nur eigene Schule und genehmigten Urlaub,
# Krankmeldungen bekommt nur das Ausbilder-Konto vom Server, Auswertung Krankheitstage
import json, datetime
from playwright.sync_api import sync_playwright
from hilfe import *

Y = datetime.date.today().year


def arbeitstage(von, bis, jahr=None):
    d, e, n = datetime.date.fromisoformat(von), datetime.date.fromisoformat(bis), 0
    while d <= e:
        if d.weekday() < 5 and d not in feiertage(d.year) and (jahr is None or d.year == jahr):
            n += 1
        d += datetime.timedelta(days=1)
    return n


def eintragen(p, azubi=None, art='schule', von=None, bis=None, tage=(), genehmigt=False, notiz=''):
    p.click('button.haupt:has-text("eintragen"):visible')
    if azubi:
        p.select_option('#w-azubi', label=azubi)
    p.click(f'#dlg label:has(input[value={art}])')
    p.fill('#w-von', von); p.fill('#w-bis', bis)
    for t in tage:
        p.click(f'#dlg label:has(input[name=w-tag]):text-is("{t}")')
    if genehmigt:
        p.check('#w-gen')
    if notiz:
        p.fill('#w-notiz', notiz)
    p.click('#dlg [data-x=ok]')


t_admin = seed()
t_ben = login('ben.beispiel', 'ben-passwort')['token']
with sync_playwright() as pw:
    b = pw.chromium.launch()
    ad = admin_seite(b); warte_sync(ad)
    ad.click('nav [data-v=azubis]')
    eintragen(ad, 'Ben Beispiel', 'krank', f'{Y}-03-02', f'{Y}-03-06', notiz='AU liegt vor')
    eintragen(ad, 'Ben Beispiel', 'krank', f'{Y-1}-12-29', f'{Y}-01-02')
    eintragen(ad, 'Ben Beispiel', 'krank', heute(), tag(6))
    eintragen(ad, 'Anna Test', 'urlaub', heute(), tag(6))
    ad.click('button.haupt:has-text("eintragen")'); ad.click('#dlg [data-x=ok]')
    ok('Azubi' in ad.inner_text('#w-fehler'), 'ohne Azubi abgelehnt')
    ad.select_option('#w-azubi', label='Cem Muster'); ad.fill('#w-von', tag(3)); ad.fill('#w-bis', tag(1)); ad.click('#dlg [data-x=ok]')
    ok('vor' in ad.inner_text('#w-fehler'), 'Bis vor Von abgelehnt')
    ad.click('#dlg [data-x=zu]')
    warte_ok(ad)

    s_admin = stand(t_admin)
    ok(len(s_admin['krank']) == 3 and all(x['azubi'] == 'a2' for x in s_admin['krank'].values()), 'Krankmeldungen auf dem Server')
    ok(len(s_admin['abw']) == 1, 'Urlaub getrennt gespeichert')
    s_ben = stand(t_ben)
    ok('krank' not in s_ben and 'konten' not in s_ben and 'krank' not in json.dumps(s_ben), 'Server liefert Azubis keine Krankmeldungen und keine Konten')

    erwartet = arbeitstage(f'{Y}-03-02', f'{Y}-03-06') + arbeitstage(f'{Y-1}-12-29', f'{Y}-01-02', Y) + arbeitstage(heute(), tag(6), Y)
    zeile = ad.locator('#krank-auswertung tr:has-text("Ben Beispiel") td').all_inner_texts()
    ok(zeile == ['Ben Beispiel', '3', str(erwartet)], f'Auswertung Ben: {zeile}, erwartet 3 / {erwartet}')
    ad.click('[data-act=jahr][data-d="-1"]')
    zeile = ad.locator('#krank-auswertung tr:has-text("Ben Beispiel") td').all_inner_texts()
    ok(zeile[1:] == ['1', str(arbeitstage(f'{Y-1}-12-29', f'{Y}-01-02', Y - 1))], f'Vorjahr nur anteilig: {zeile}')
    ad.click('[data-act=jahr][data-d="1"]')
    ad.screenshot(path='test/out/admin-abwesenheit.png', full_page=True)
    ad.click('nav [data-v=heute]')
    ok('Ben Beispiel (Krank)' in ad.inner_text('.weg') and 'Anna Test (Urlaub)' in ad.inner_text('.weg'), 'Ausbilder sieht heute Krank und Urlaub')

    # ---------- Ben am eigenen Handy ----------
    ben = azubi_seite(b, 'a2'); warte_sync(ben)
    ok('Krank' not in ben.inner_text('#v-heute') and 'Anna Test (Urlaub)' in ben.inner_text('.weg'), 'Ben sieht Annas Urlaub, aber keine Krankmeldung')
    ben.click('nav [data-v=abw]')
    ok('Keine aktuellen' in ben.inner_text('#v-abw'), 'Ben: keine eigenen Einträge, Krank nicht gelistet')
    ben.click('#v-abw button.haupt')
    arten = ben.locator('#dlg input[name=w-art]').evaluate_all('l => l.map(x => x.value)')
    ok(arten == ['schule', 'urlaub'], 'Azubi kann kein Krank wählen: ' + str(arten))
    ok(ben.locator('#w-azubi').count() == 0, 'Azubi trägt nur für sich selbst ein')
    ben.click('#dlg [data-x=zu]')
    eintragen(ben, None, 'schule', montag(), tag(60), tage=['Di', 'Do'])
    eintragen(ben, None, 'urlaub', tag(20), tag(24))
    ok('genehmigt' in ben.inner_text('#w-fehler'), 'Urlaub ohne Genehmigung abgelehnt')
    ben.check('#w-gen'); ben.click('#dlg [data-x=ok]')
    warte_ok(ben)
    vom_ben = [x for x in stand(t_admin)['abw'].values() if x.get('erfasst') == 'azubi:a2']
    ok(len(vom_ben) == 2, 'Bens Einträge auf dem Server')
    schule = next((x for x in vom_ben if x['art'] == 'schule'), {})
    ok(schule.get('tage') == [2, 4], 'Schultage Di und Do gespeichert')
    ben.click('#v-abw .eintrag:has-text("Berufsschule") button'); ben.click('#dlg [data-x=del]'); ben.click('#dlg [data-x="1"]')
    warte_ok(ben)
    ok(stand(t_admin)['abw'][schule['id']].get('geloescht') is True, 'eigener Eintrag gelöscht')
    k = ben.evaluate("""new Promise(r => { const q = indexedDB.open('fricke-azubi'); q.onsuccess = () => {
        const g = q.result.transaction('kv').objectStore('kv').get('zustand'); g.onsuccess = () => r(JSON.stringify(g.result.krank)); }; })""")
    ok(k == '{}', 'keine Krankmeldung im Speicher von Bens Handy')
    ben.screenshot(path='test/out/azubi-abwesend.png', full_page=True)

    # ---------- Server lehnt unerlaubte Einträge ab ----------
    urlaub_anna = next(x for x in s_admin['abw'].values() if x['azubi'] == 'a1')
    tests = {
        'krank-eintragen': {'id': 'x1', 'azubi': 'a2', 'art': 'krank', 'von': heute(), 'bis': heute(), 't': 0},
        'fuer-andere': {'id': 'x2', 'azubi': 'a3', 'art': 'schule', 'von': heute(), 'bis': heute(), 't': 0},
        urlaub_anna['id']: {**urlaub_anna, 'azubi': 'a2', 'von': tag(1), 't': 0},
        'urlaub-ungenehmigt': {'id': 'x3', 'azubi': 'a2', 'art': 'urlaub', 'von': heute(), 'bis': heute(), 't': 0},
    }
    s, j, _ = api('POST', '/api/abw', {'eintraege': tests}, t_ben)
    ok(sorted(j['abgelehnt']) == sorted(tests.keys()) and not j['ok'], 'Server lehnt Krank, fremde und Ausbilder-Einträge ab')
    s2 = stand(t_admin)
    ok(len(s2['krank']) == 3 and s2['abw'][urlaub_anna['id']]['azubi'] == 'a1', 'Daten unverändert')
    ben.evaluate("abwSetzen({id: 'y', azubi: 'a2', art: 'krank', von: heute(), bis: heute(), t: Date.now()})")
    ok(ben.evaluate("Object.keys(S.pendingKrank).length") == 0, 'App verwirft Krankmeldung vom Azubi-Konto')

    # ---------- Ausbilder sieht Azubi-Einträge, verschiebt Krank -> Urlaub ----------
    ad.click('#sync'); warte_sync(ad)
    ad.click('nav [data-v=azubis]')
    ok('vom Azubi eingetragen' in ad.inner_text('#abw-liste'), 'Ausbilder sieht Einträge der Azubis')
    ad.click('#abw-liste .eintrag:has-text("Krank") button >> nth=0')
    ad.click('#dlg label:has(input[value=urlaub])'); ad.click('#dlg [data-x=ok]')
    warte_ok(ad)
    s3 = stand(t_admin)
    ok(sum(1 for x in s3['krank'].values() if not x.get('geloescht')) == 2, 'Art geändert: Krankmeldung entfernt')
    ok(sum(1 for x in s3['abw'].values() if x['art'] == 'urlaub' and x['azubi'] == 'a2' and x.get('erfasst') == 'admin') == 1, 'als Urlaub gespeichert')
    for x in (ad, ben):
        ok(not x.fehler, 'keine JS-Fehler ' + ' | '.join(x.fehler))
    b.close()
ende()
