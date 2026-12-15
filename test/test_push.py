# Push-Nachrichten: Anmelden der Handys, Schalter des Ausbilders, neue Aufgabe, Morgen- und Nachmittagsnachricht, Abwesende
import json, subprocess, time
from playwright.sync_api import sync_playwright
from hilfe import *

LOG = 'test/out/push.jsonl'
open(LOG, 'w').close()
emp = subprocess.Popen(['node', 'test/push_empfaenger.js', '8799', LOG], stdout=subprocess.PIPE, text=True)
keys = json.loads(emp.stdout.readline())


def abo(pfad):
    return {'endpoint': 'http://127.0.0.1:8799/' + pfad, 'keys': keys}


def nachrichten(warten=2.0):
    time.sleep(warten)
    return [json.loads(z) for z in open(LOG, encoding='utf-8') if z.strip()]


try:
    t_admin = seed()
    tok = {a: login(BENUTZER[a], PW[a])['token'] for a in PW}
    schluessel = api('GET', '/api/push-schluessel')[1]['schluessel']
    ok(len(schluessel) == 87, 'Server-Schlüssel abrufbar')
    ok(api('GET', '/api/push-schluessel')[1]['schluessel'] == schluessel, 'Schlüssel bleibt gleich')

    # Handys anmelden
    for a in PW:
        ok(api('POST', '/api/push-abo', {'abo': abo(a)}, tok[a])[0] == 200, f'Handy von {BENUTZER[a]} angemeldet')
    ok(api('POST', '/api/push-abo', {'abo': abo('weg/ben')}, tok['a2'])[0] == 200, 'zweites Handy von Ben angemeldet')
    ok(api('POST', '/api/push-abo', {'abo': {**abo('x'), 'endpoint': 'https://evil.example.com/x'}}, tok['a1'])[0] == 400, 'fremde Push-Adresse abgelehnt')
    ok(api('POST', '/api/push-abo', {'abo': {**abo('x'), 'endpoint': 'https://fcm.googleapis.com:8443/x'}}, tok['a1'])[0] == 400, 'fremder Port abgelehnt')
    ok(api('POST', '/api/push-abo', {'abo': {'endpoint': abo('x')['endpoint'], 'keys': {'p256dh': 'abc', 'auth': 'abc'}}}, tok['a1'])[0] == 400, 'ungültige Schlüssel abgelehnt')
    ok(api('POST', '/api/push-abo', {'abo': abo('admin')}, t_admin)[0] == 403, 'Ausbilder kann kein Handy anmelden')
    ok(api('POST', '/api/push-abo', {'abo': abo('x')})[0] == 401, 'ohne Anmeldung abgelehnt')

    # Cem heute in der Berufsschule
    st = stand(t_admin)
    ok(api('POST', '/api/abw', {'eintraege': {'s1': {'azubi': 'a3', 'art': 'schule', 'von': heute(), 'bis': heute(), 'tage': [], 't': 0}}}, t_admin)[1]['ok'] == ['s1'], 'Cem heute in der Schule')

    # Schalter aus: neue Aufgabe ohne Nachricht
    d = beispieldaten()
    d['aufgaben'].append({'id': 't4', 'titel': 'Ölfass wechseln', 'art': 'einmalig', 'datum': heute(), 'zustaendig': 'a1', 'aktiv': True})
    s, j, _ = api('PUT', '/api/daten', {'daten': d, 'version': st['version']}, t_admin); v = j['version']
    ok(nachrichten() == [], 'Schalter aus: keine Nachricht')

    # Schalter an, neue Aufgabe ohne Zuständigen: an alle Anwesenden
    d['push'] = True
    d['aufgaben'].append({'id': 't5', 'titel': 'Hof kehren', 'art': 'einmalig', 'datum': heute(), 'zustaendig': None, 'aktiv': True})
    s, j, _ = api('PUT', '/api/daten', {'daten': d, 'version': v}, t_admin); v = j['version']
    n = nachrichten(3)
    ok(all(x['jwt'] and x['enc'] == 'aes128gcm' and 'fehler' not in x for x in n) and n, 'Signatur gültig, Nachricht entschlüsselbar')
    neu = [x for x in n if x['tag'] == 'neu']
    ok(sorted(x['pfad'] for x in neu) == ['/a1', '/a2', '/weg/ben'], 'neue Aufgabe an Anna und Ben, nicht an Cem (Schule)')
    ok(all(x['titel'] == 'Neue Aufgabe für heute' and x['text'] == 'Hof kehren' for x in neu), 'Text der neuen Aufgabe')

    morgen = [x for x in n if x['tag'] == 'morgen']
    # /weg/ben kann schon nach der ersten Nachricht (410) entfernt sein
    an = lambda l: sorted(x['pfad'] for x in l if x['pfad'] != '/weg/ben')
    ok(an(morgen) == ['/a1', '/a2'], 'Morgen-Nachricht an Anwesende')
    ok(morgen and morgen[0]['titel'] == 'Heute steht an' and morgen[0]['text'].startswith('5 Aufgaben: Reifenlager sortieren'), 'Morgen: alles, Überfälliges zuerst ' + (morgen[0]['text'] if morgen else ''))
    nach = [x for x in n if x['tag'] == 'nachmittag']
    ok(an(nach) == ['/a1', '/a2'], 'Nachmittag-Nachricht an Anwesende')
    titel = {x['pfad']: x['titel'] for x in nach}
    ok(titel.get('/a1') == 'Bitte abhaken' and titel.get('/a2') == 'Noch offen heute', 'Nachmittag: Verantwortliche Anna bekommt „Bitte abhaken“ ' + str(titel))
    ok([x['text'] for x in nach if x['pfad'] == '/a1'][0].startswith('Du hakst heute ab. Noch offen: '), 'Text für den Verantwortlichen')

    # abgelaufenes Abo (410) wurde entfernt
    open(LOG, 'w').close()
    d['aufgaben'].append({'id': 't6', 'titel': 'Reifen einlagern', 'art': 'einmalig', 'datum': heute(), 'zustaendig': 'a2', 'aktiv': True})
    s, j, _ = api('PUT', '/api/daten', {'daten': d, 'version': v}, t_admin); v = j['version']
    n = nachrichten()
    ok([x['pfad'] for x in n] == ['/a2'] and n[0]['text'] == 'Reifen einlagern', 'Aufgabe mit Zuständigem nur an ihn, Abo mit 410 entfernt')

    # Zuständiger abwesend: an alle Anwesenden
    open(LOG, 'w').close()
    d['aufgaben'].append({'id': 't7', 'titel': 'Lager zählen', 'art': 'einmalig', 'datum': heute(), 'zustaendig': 'a3', 'aktiv': True})
    s, j, _ = api('PUT', '/api/daten', {'daten': d, 'version': v}, t_admin); v = j['version']
    ok(sorted(x['pfad'] for x in nachrichten()) == ['/a1', '/a2'], 'Zuständiger in der Schule: an alle Anwesenden')

    # Aufgabe für morgen oder Änderung an bestehender: keine Nachricht; Erinnerungen nur einmal am Tag
    open(LOG, 'w').close()
    d['aufgaben'].append({'id': 't8', 'titel': 'Später', 'art': 'einmalig', 'datum': tag(1), 'zustaendig': None, 'aktiv': True})
    d['aufgaben'][0]['titel'] = 'Müll rausbringen'
    s, j, _ = api('PUT', '/api/daten', {'daten': d, 'version': v}, t_admin); v = j['version']
    ok(nachrichten(2.5) == [], 'keine Nachricht für morgen, keine doppelte Erinnerung')

    # Test-Nachricht vom Ausbilder: an alle mit Handy, auch Abwesende; Azubi darf nicht
    open(LOG, 'w').close()
    s, j, _ = api('POST', '/api/push-test', {'azubi': ''}, t_admin)
    n = nachrichten(1)
    ok(s == 200 and j == {'geraete': 3, 'angenommen': 3} and sorted(x['pfad'] for x in n) == ['/a1', '/a2', '/a3'], 'Test an alle: 3 Handys ' + str(j))
    ok(n and n[0]['titel'] == 'Test-Nachricht', 'Titel der Test-Nachricht')
    open(LOG, 'w').close()
    s, j, _ = api('POST', '/api/push-test', {'azubi': 'a3'}, t_admin)
    ok(j == {'geraete': 1, 'angenommen': 1} and [x['pfad'] for x in nachrichten(1)] == ['/a3'], 'Test nur an Cem')
    ok(api('POST', '/api/push-test', {'azubi': ''}, tok['a2'])[0] == 403, 'Azubi darf keine Test-Nachricht senden')
    ok(api('POST', '/api/push-test', {'azubi': 'zz'}, t_admin)[0] == 400, 'unbekannter Azubi abgelehnt')

    # Abmelden mit Handy-Adresse löscht das Abo
    open(LOG, 'w').close()
    api('POST', '/api/logout', {'endpoint': abo('a1')['endpoint']}, tok['a1'])
    d['aufgaben'].append({'id': 't9', 'titel': 'Werkzeug prüfen', 'art': 'einmalig', 'datum': heute(), 'zustaendig': None, 'aktiv': True})
    s, j, _ = api('PUT', '/api/daten', {'daten': d, 'version': v}, t_admin); v = j['version']
    n = sorted(x['pfad'] for x in nachrichten()); ok(n == ['/a2'], 'nach Abmelden keine Nachricht mehr an Anna ' + str(n))

    # Oberfläche: Schalter beim Ausbilder, Hinweis beim Azubi
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = admin_seite(b); warte_sync(p)
        p.click('nav [data-v=einst]')
        ok(p.is_checked('#push-an'), 'Ausbilder sieht Schalter an')
        p.uncheck('#push-an'); warte_ok(p)
        ok(stand(t_admin)['daten']['push'] is False, 'Schalter aus gespeichert')
        p.select_option('#push-test-an', 'a2'); p.click('[data-act=push-test]')
        p.wait_for_function("document.querySelector('#push-test-meldung').textContent.includes('angenommen')")
        ok('An 1 Handy gesendet, 1 vom Push-Dienst angenommen' in p.inner_text('#push-test-meldung'), 'Test-Knopf meldet Ergebnis')
        p.select_option('#push-test-an', 'a1'); p.click('[data-act=push-test]')
        p.wait_for_function("document.querySelector('#push-test-meldung').textContent.includes('Kein Handy')")
        ok(True, 'Test-Knopf: Azubi ohne Handy gemeldet')
        p.screenshot(path='test/out/push-admin.png', full_page=True)
        ok(not p.fehler, 'keine JS-Fehler Ausbilder ' + ' | '.join(p.fehler))
        q = azubi_seite(b, 'a2')
        q.context.add_init_script("Object.defineProperty(Notification, 'permission', {get: () => 'default'})")  # Test-Browser meldet sonst 'denied'
        q.reload(); warte_sync(q)
        q.click('nav [data-v=einst]')
        q.wait_for_selector('#push-box p')
        ok('zurzeit ausgeschaltet' in q.inner_text('#push-box'), 'Azubi sieht: Ausbilder hat ausgeschaltet')
        ok(q.locator('#push-box [data-act=push-ein]').count() == 1, 'Azubi sieht Knopf „erlauben“')
        q.screenshot(path='test/out/push-azubi.png', full_page=True)
        # Karte auf „Heute“: da, solange Push nicht an ist; „Später“ blendet sie aus
        q.click('nav [data-v=heute]')
        q.wait_for_selector('#push-karte .push-karte')
        ok('Push-Nachrichten einschalten' in q.inner_text('#push-karte') and q.locator('#push-karte [data-act=push-ein]').count() == 1, 'Karte auf Heute mit Einschalten-Knopf')
        q.screenshot(path='test/out/push-karte.png')
        q.click('#push-karte [data-act=push-spaeter]')
        ok(q.locator('#push-karte .push-karte').count() == 0, '„Später“ blendet die Karte aus')
        spaeter = int(q.evaluate("localStorage.getItem('push_spaeter')")) / 1000 - time.time()
        ok(2 * 86400 - 60 < spaeter <= 2 * 86400, 'ausgeblendet für 2 Tage')
        q.reload(); warte_sync(q)
        ok(q.locator('#push-karte .push-karte').count() == 0, 'nach Neuladen weiter ausgeblendet')
        q.evaluate("localStorage.setItem('push_spaeter', String(Date.now() - 1000))"); q.reload(); warte_sync(q)
        q.wait_for_selector('#push-karte .push-karte')
        ok(True, 'nach Ablauf wieder da (keine Obergrenze)')
        ok(p.locator('#push-karte').count() == 0, 'Ausbilder sieht keine Karte')
        r = azubi_seite(b, 'a1'); warte_sync(r)  # Test-Browser: Erlaubnis 'denied' = blockiert
        ok(r.locator('#push-karte .push-karte').count() == 0, 'blockiert: keine Karte')
        ok(not r.fehler, 'keine JS-Fehler blockiert ' + ' | '.join(r.fehler))
        ok(not q.fehler, 'keine JS-Fehler Azubi ' + ' | '.join(q.fehler))
        b.close()
finally:
    emp.terminate()
ende()
