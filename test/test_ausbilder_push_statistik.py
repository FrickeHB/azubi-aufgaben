# Ausbilder: Push, sobald alle Aufgaben des Tages erledigt sind; Statistik je Verantwortlichem im Verlauf
import json, subprocess, time, datetime
from playwright.sync_api import sync_playwright
from hilfe import *

LOG = 'test/out/push-ausbilder.jsonl'
open(LOG, 'w').close()
emp = subprocess.Popen(['node', 'test/push_empfaenger.js', '8799', LOG], stdout=subprocess.PIPE, text=True)
keys = json.loads(emp.stdout.readline())
abo = lambda pfad: {'endpoint': 'http://127.0.0.1:8799/' + pfad, 'keys': keys}


def nachrichten(warten=1.5):
    time.sleep(warten)
    return [json.loads(z) for z in open(LOG, encoding='utf-8') if z.strip()]


H = heute()
D = datetime.date.today()
mo = datetime.date.fromisoformat(montag())
start = mo - datetime.timedelta(days=14)          # Rotation: vorletzte Woche Anna, letzte Ben, diese Cem
d = beispieldaten()
d['rotation']['start'] = start.isoformat()
d['aufgaben'][2]['aktiv'] = False                  # ohne einmalige Aufgabe, damit die Rechnung einfach bleibt
try:
    t_admin = seed(d)
    tok = {a: login(BENUTZER[a], PW[a])['token'] for a in PW}
    ok(api('POST', '/api/push-abo', {'abo': abo('ausbilder')}, t_admin)[0] == 200, 'Ausbilder meldet Handy an')
    ok(api('POST', '/api/push-abo', {'abo': abo('cem')}, tok['a3'])[0] == 200, 'Cem meldet Handy an')

    # Test-Nachricht an sich selbst
    s, j, _ = api('POST', '/api/push-test', {'azubi': 'ich'}, t_admin)
    ok(j == {'geraete': 1, 'angenommen': 1} and [x['pfad'] for x in nachrichten()] == ['/ausbilder'], 'Test-Nachricht an mich selbst')
    open(LOG, 'w').close()

    # Vergangene Tage abhaken (Cem ist diese Woche verantwortlich und darf nachtragen):
    # Annas Woche komplett, Bens Woche nur Müll, Cems Tage bis gestern komplett außer dem letzten
    haken, tage = {}, []
    tg = start
    while tg < D:
        if tg not in feiertage(tg.year):
            tage.append(tg)
        tg += datetime.timedelta(days=1)
    for tg in tage:
        woche = (tg - start).days // 7
        auf = ['t1', 't2'] if woche == 0 or (woche == 2 and tg != tage[-1]) else ['t1']
        for a in auf:
            haken[f'{tg.isoformat()}|{a}'] = {'e': True, 'von': 'a3', 't': 0}
    r = api('POST', '/api/status', {'eintraege': haken}, tok['a3'])[1]
    ok(not r['abgelehnt'], 'Vergangene Tage nachgetragen')
    ok(nachrichten() == [], 'kein Push für vergangene Tage')

    # Heute: erst eine Aufgabe, dann die zweite -> genau ein Push an den Ausbilder
    api('POST', '/api/status', {'eintraege': {f'{H}|t1': {'e': True, 'von': 'a3', 't': 0}}}, tok['a3'])
    ok(nachrichten() == [], 'eine von zwei erledigt: noch kein Push')
    api('POST', '/api/status', {'eintraege': {f'{H}|t2': {'e': True, 'von': 'a1', 't': 0}}}, tok['a3'])
    n = nachrichten()
    ok([x['pfad'] for x in n] == ['/ausbilder'], 'alles erledigt: Push nur an den Ausbilder')
    ok(n and n[0]['titel'] == 'Alle Aufgaben erledigt' and n[0]['text'].startswith('2 Aufgaben um ') and n[0]['text'].endswith('Verantwortlich: Cem Muster'),
       'Text: ' + (n[0]['text'] if n else ''))
    open(LOG, 'w').close()
    api('POST', '/api/status', {'eintraege': {f'{H}|t2': {'e': False, 'von': None, 't': int(time.time() * 1000)}}}, tok['a3'])
    api('POST', '/api/status', {'eintraege': {f'{H}|t2': {'e': True, 'von': 'a1', 't': int(time.time() * 1000) + 5}}}, tok['a3'])
    ok(nachrichten() == [], 'nach Entfernen und erneutem Abhaken kein zweiter Push')

    # Erwartete Statistik (nur laufendes Jahr, bis gestern)
    erw = {}
    for tg in tage:
        if tg.year != D.year:
            continue
        wer = ['Anna Test', 'Ben Beispiel', 'Cem Muster'][(tg - start).days // 7]
        voll = (tg - start).days // 7 == 0 or ((tg - start).days // 7 == 2 and tg != tage[-1])
        z = erw.setdefault(wer, [0, 0]); z[0] += 1; z[1] += voll

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = admin_seite(b); warte_sync(p)
        p.click('nav [data-v=verlauf]')
        zeilen = [r.split('\t') for r in p.locator('#statistik table tr').all_inner_texts()[1:]]
        ist = {z[0]: [int(z[1]), int(z[2])] for z in zeilen}
        ok(ist == erw, f'Statistik je Verantwortlichem {ist} erwartet {erw}')
        quote = {z[0]: z[3] for z in zeilen}
        ok(all(quote[w] == f'{round(v[1] / v[0] * 100)} %' for w, v in erw.items()), f'Quoten {quote}')
        if erw.get('Anna Test'):
            ok(quote['Anna Test'] == '100 %', 'Anna 100 %')
        if erw.get('Ben Beispiel'):
            ok(quote['Ben Beispiel'] == '0 %', 'Ben 0 %')
        wochen = p.locator('#statistik .tag')
        ok(wochen.count() == len({(tg - start).days // 7 for tg in tage if tg.year == D.year}), 'eine Zeile je Woche')
        ok('Cem Muster' in wochen.first.inner_text(), 'neueste Woche oben')
        p.screenshot(path='test/out/statistik.png', full_page=True)
        wochen.last.click()
        titel = p.locator('#v-verlauf .datumnav .titel').first.inner_text()
        ok(f'KW {start.isocalendar()[1]} · {start.day:02d}.{start.month:02d}.' in titel, 'Klick auf älteste Woche springt dorthin: ' + titel)
        p.click('nav [data-v=einst]')
        ok(p.locator('#push-box').count() == 1 and p.locator('#push-test-an option[value=ich]').count() == 1, 'Optionen: Ausbilder-Handy und „Mich selbst“')
        p.screenshot(path='test/out/optionen-ausbilder.png', full_page=True)
        ok(not p.fehler, 'keine JS-Fehler ' + ' | '.join(p.fehler))
        b.close()
finally:
    emp.terminate()
ende()
