# Abwesenheiten: Admin trägt Schule/Urlaub/Krank ein, Azubis nur Schule und genehmigten Urlaub,
# Krankmeldungen nur im Admin-Repo und nie auf Azubi-Geräten, Auswertung Krankheitstage
import json, datetime
from playwright.sync_api import sync_playwright
from hilfe import *

Y = datetime.date.today().year


def arbeitstage(von, bis, jahr=None):
    d, e, n = datetime.date.fromisoformat(von), datetime.date.fromisoformat(bis), 0
    while d <= e:
        if d.weekday() < 5 and (jahr is None or d.year == jahr):
            n += 1
        d += datetime.timedelta(days=1)
    return n


def datei(repo, pfad):
    s = zustand()[repo]
    return json.loads(s[pfad])['e'] if pfad in s else {}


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


reset()
seed('test/daten', {'daten.json': beispieldaten()})
mock('/_perm', {'azubi': {'test/daten': 'r', 'test/status': 'rw', 'test/admin': 'none'}})
R = dict(status_repo='test/status')
with sync_playwright() as pw:
    b = pw.chromium.launch()
    # ---------- Admin ----------
    ad = seite(b, 'admin', admin_repo='test/admin', **R); warte_sync(ad)
    ad.click('nav [data-v=azubis]')
    ok(ad.is_visible('#krank-auswertung') and 'Datenschutz' not in ad.inner_text('#krank-auswertung'), 'Auswertung ohne Datenschutz-Warnung bei eigenem Admin-Repo')
    eintragen(ad, 'Ben Beispiel', 'krank', f'{Y}-03-02', f'{Y}-03-06', notiz='AU liegt vor')
    eintragen(ad, 'Ben Beispiel', 'krank', f'{Y-1}-12-29', f'{Y}-01-02')
    eintragen(ad, 'Ben Beispiel', 'krank', heute(), tag(6))
    eintragen(ad, 'Anna Test', 'urlaub', heute(), tag(6))
    # Fehlerfälle
    ad.click('button.haupt:has-text("eintragen")'); ad.click('#dlg [data-x=ok]')
    ok('Azubi' in ad.inner_text('#w-fehler'), 'ohne Azubi abgelehnt')
    ad.select_option('#w-azubi', label='Cem Muster'); ad.fill('#w-von', tag(3)); ad.fill('#w-bis', tag(1)); ad.click('#dlg [data-x=ok]')
    ok('vor' in ad.inner_text('#w-fehler'), 'Bis vor Von abgelehnt')
    ad.click('#dlg [data-x=zu]')
    ad.wait_for_function("document.querySelector('#sync').className === 'ok'")

    krank = datei('test/admin', 'krank.json')
    ok(len(krank) == 3 and all(x['art'] == 'krank' and x['azubi'] == 'a2' for x in krank.values()), 'Krankmeldungen im Admin-Repo')
    abw = datei('test/status', 'abwesenheiten.json')
    ok(len(abw) == 1 and list(abw.values())[0]['art'] == 'urlaub', 'Urlaub im Status-Repo, keine Krankmeldung dort')
    alles = json.dumps(zustand()['test/daten']) + json.dumps(zustand()['test/status'])
    ok('krank' not in alles, 'keine Krankmeldung in Daten- oder Status-Repo')

    # Auswertung
    erwartet = arbeitstage(f'{Y}-03-02', f'{Y}-03-06') + arbeitstage(f'{Y-1}-12-29', f'{Y}-01-02', Y) + arbeitstage(heute(), tag(6), Y)
    zeile = ad.locator('#krank-auswertung tr:has-text("Ben Beispiel") td').all_inner_texts()
    ok(zeile == ['Ben Beispiel', '3', str(erwartet)], f'Auswertung Ben: {zeile}, erwartet 3 / {erwartet}')
    summe = ad.locator('#krank-auswertung tr.summe td').all_inner_texts()
    ok(summe[1:] == ['3', str(erwartet)], 'Summenzeile')
    ad.click('[data-act=jahr][data-d="-1"]')
    zeile = ad.locator('#krank-auswertung tr:has-text("Ben Beispiel") td').all_inner_texts()
    ok(zeile[1:] == ['1', str(arbeitstage(f'{Y-1}-12-29', f'{Y}-01-02', Y - 1))], f'Vorjahr nur anteilig: {zeile}')
    ad.click('[data-act=jahr][data-d="1"]')
    ad.screenshot(path='test/out/admin-abwesenheit.png', full_page=True)

    ad.click('nav [data-v=heute]')
    weg = ad.inner_text('.weg')
    ok('Ben Beispiel (Krank)' in weg and 'Anna Test (Urlaub)' in weg, 'Admin sieht heute Krank und Urlaub')

    # ---------- Azubi-Handy Ben ----------
    ben = seite(b, 'handy', token='azubi', ich='a2', **R)
    anfragen = []
    ben.on('request', lambda r: anfragen.append(r.url))
    warte_sync(ben)
    ok('Krank' not in ben.inner_text('#v-heute'), 'Ben sieht seine Krankmeldung nicht')
    ok('Anna Test (Urlaub)' in ben.inner_text('.weg'), 'Ben sieht Annas Urlaub')
    ben.click('nav [data-v=abw]')
    ok('Keine aktuellen' in ben.inner_text('#v-abw'), 'Ben: noch keine eigenen Einträge, Krank nicht gelistet')
    ben.click('#v-abw button.haupt')
    arten = ben.locator('#dlg input[name=w-art]').evaluate_all('l => l.map(x => x.value)')
    ok(arten == ['schule', 'urlaub'], 'Azubi kann kein Krank wählen: ' + str(arten))
    ok(ben.locator('#w-azubi').count() == 0, 'Handy trägt nur für sich selbst ein')
    ben.click('#dlg [data-x=zu]')
    eintragen(ben, None, 'schule', montag(), tag(60), tage=['Di', 'Do'])
    eintragen(ben, None, 'urlaub', tag(20), tag(24))
    ok('genehmigt' in ben.inner_text('#w-fehler'), 'Urlaub ohne Genehmigung abgelehnt')
    ben.check('#w-gen'); ben.click('#dlg [data-x=ok]')
    warte_sync(ben)
    abw = datei('test/status', 'abwesenheiten.json')
    vom_ben = [x for x in abw.values() if x.get('erfasst') == 'azubi:a2']
    ok(len(vom_ben) == 2, 'Bens Einträge im Status-Repo')
    schule = next((x for x in vom_ben if x['art'] == 'schule'), {})
    ok(schule.get('tage') == [2, 4], 'Schultage Di und Do gespeichert')
    ok(any(x['art'] == 'urlaub' and x.get('genehmigt') for x in vom_ben), 'Urlaub als genehmigt markiert')
    ok(not any('test/admin' in u for u in anfragen), 'Azubi-Handy fragt das Admin-Repo nie ab')
    k = ben.evaluate("""new Promise(r => { const q = indexedDB.open('fricke-azubi'); q.onsuccess = () => {
        const g = q.result.transaction('kv').objectStore('kv').get('zustand'); g.onsuccess = () => r(JSON.stringify(g.result.krank)); }; })""")
    ok(k == '{"sha":null,"e":{}}', 'keine Krankmeldung im Speicher des Azubi-Geräts: ' + k)
    # Schule löschen
    ben.click('#v-abw .eintrag:has-text("Berufsschule") button'); ben.click('#dlg [data-x=del]'); ben.click('#dlg [data-x="1"]')
    warte_sync(ben)
    ok(datei('test/status', 'abwesenheiten.json')[schule['id']].get('geloescht') is True, 'eigener Eintrag gelöscht')
    ben.screenshot(path='test/out/handy-abwesend.png', full_page=True)

    # ---------- Azubi-Handy Anna: Admin-Eintrag nicht bearbeitbar ----------
    anna = seite(b, 'handy', token='azubi', ich='a1', **R); warte_sync(anna)
    anna.click('nav [data-v=abw]')
    ok('Urlaub' in anna.inner_text('#v-abw') and anna.locator('#v-abw .eintrag button').count() == 0, 'Admin-Eintrag für Azubi nicht änderbar')
    # Versuch über die Konsole: Krank vom Azubi-Gerät wird verworfen
    anna.evaluate("abwSetzen({id: 'x', azubi: 'a3', art: 'krank', von: '2026-01-05', bis: '2026-01-05', t: Date.now()})")
    ok(anna.evaluate("Object.keys(S.pendingKrank).length") == 0, 'Krankmeldung vom Azubi-Gerät wird verworfen')

    # ---------- Tablet ----------
    t = seite(b, 'tablet', token='azubi', **R); warte_sync(t)
    ok('Krank' not in t.inner_text('#v-heute') and 'Anna Test (Urlaub)' in t.inner_text('.weg'), 'Tablet zeigt Urlaub, aber keine Krankmeldung')
    t.click('#v-heute .task:has-text("fegen")')
    ok('Urlaub' in t.inner_text('#dlg [data-z=a1]') and 'Krank' not in t.inner_text('#dlg'), 'Abhak-Dialog markiert Abwesende ohne Krank')
    t.click('#dlg [data-x=zu]')

    # ---------- Admin sieht Azubi-Einträge, verschiebt Krank -> Urlaub ----------
    ad.click('#sync'); warte_sync(ad)
    ad.click('nav [data-v=azubis]')
    ok('vom Azubi eingetragen' in ad.inner_text('#abw-liste'), 'Admin sieht Einträge der Azubis')
    ad.click('#abw-liste .eintrag:has-text("Krank") button >> nth=0')
    ad.click('#dlg label:has(input[value=urlaub])'); ad.click('#dlg [data-x=ok]')
    ad.wait_for_function("document.querySelector('#sync').className === 'ok'")
    krank = datei('test/admin', 'krank.json')
    ok(sum(1 for x in krank.values() if not x.get('geloescht')) == 2, 'Art geändert: aus krank.json entfernt')
    ok(sum(1 for x in datei('test/status', 'abwesenheiten.json').values() if x['art'] == 'urlaub' and x['azubi'] == 'a2' and x.get('erfasst') == 'admin') == 1, 'als Urlaub im Status-Repo')

    # ---------- Ohne eigenes Admin-Repo: Warnung ----------
    ad2 = seite(b, 'admin', **R); warte_sync(ad2)
    ad2.click('nav [data-v=azubis]')
    ok('Datenschutz' in ad2.inner_text('#krank-auswertung'), 'Warnung ohne eigenes Admin-Repo')

    for x in (ad, ben, anna, t, ad2):
        ok(not x.fehler, 'keine JS-Fehler ' + ' | '.join(x.fehler))
    b.close()
ende()
