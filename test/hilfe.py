# Gemeinsame Testhilfen: Mock ansprechen, Seiten mit Rolle öffnen, Ergebnisse melden
import json, sys, base64, datetime, urllib.request

APP = 'http://localhost:8765/'
MOCK = 'http://localhost:9099'
FEHLER = []


def ok(bed, text):
    print(('ok ' if bed else 'FEHLER ') + text)
    if not bed:
        FEHLER.append(text)


def ende():
    if FEHLER:
        print(f'{len(FEHLER)} FEHLER')
        sys.exit(1)
    print('ALLES OK')


def mock(pfad, body=None, method=None, token='admin'):
    daten = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(MOCK + pfad, data=daten, method=method or ('POST' if daten else 'GET'),
                                 headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req) as r:
        t = r.read()
        return json.loads(t) if t else None


def zustand():
    return mock('/_state')


def reset():
    mock('/_reset', {})


def seed(repo, dateien):
    """Legt Dateien per Git-Data-API in den Mock (ein Commit)."""
    ref = mock(f'/repos/{repo}/git/ref/heads/main')['object']['sha']
    tree = mock(f'/repos/{repo}/git/commits/{ref}')['tree']['sha']
    eintraege = []
    for pfad, inhalt in dateien.items():
        text = inhalt if isinstance(inhalt, str) else json.dumps(inhalt)
        b = mock(f'/repos/{repo}/git/blobs', {'content': text, 'encoding': 'utf-8'})
        eintraege.append({'path': pfad, 'mode': '100644', 'type': 'blob', 'sha': b['sha']})
    t = mock(f'/repos/{repo}/git/trees', {'base_tree': tree, 'tree': eintraege})
    c = mock(f'/repos/{repo}/git/commits', {'message': 'seed', 'tree': t['sha'], 'parents': [ref]})
    mock(f'/repos/{repo}/git/refs/heads/main', {'sha': c['sha']}, 'PATCH')


def heute():
    return datetime.date.today().isoformat()


def tag(n):
    return (datetime.date.today() + datetime.timedelta(days=n)).isoformat()


def montag():
    d = datetime.date.today()
    return (d - datetime.timedelta(days=d.weekday())).isoformat()


ALLE_TAGE = [1, 2, 3, 4, 5, 6, 7]


def beispieldaten():
    """Drei erfundene Azubis, Rotation ab dieser Woche: Anna ist verantwortlich."""
    return {
        'version': 1,
        'azubis': [{'id': 'a1', 'name': 'Anna Test', 'aktiv': True},
                   {'id': 'a2', 'name': 'Ben Beispiel', 'aktiv': True},
                   {'id': 'a3', 'name': 'Cem Muster', 'aktiv': True}],
        'aufgaben': [
            {'id': 't1', 'titel': 'Müll entsorgen', 'art': 'taeglich', 'tage': ALLE_TAGE, 'zustaendig': 'a2', 'aktiv': True, 'ab': tag(-30)},
            {'id': 't2', 'titel': 'Werkstatt fegen', 'art': 'taeglich', 'tage': ALLE_TAGE, 'zustaendig': None, 'aktiv': True, 'ab': tag(-30)},
            {'id': 't3', 'titel': 'Reifenlager sortieren', 'art': 'einmalig', 'datum': tag(-1), 'zustaendig': 'a3', 'aktiv': True, 'ab': tag(-2)},
        ],
        'rotation': {'start': montag()},
        'wochen': {},
        'geaendert': None,
    }


def seite(browser, rolle, token='admin', ich=None, status_repo=None, repo='test/daten', admin_repo=None):
    """Neuer Kontext mit fertig eingerichtetem Gerät."""
    ctx = browser.new_context(viewport={'width': 800, 'height': 1100}, service_workers='block', accept_downloads=True)
    werte = {'gh_api': MOCK, 'gh_repo': repo, 'gh_token': token, 'rolle': rolle}
    if ich:
        werte['ich'] = ich
    if status_repo:
        werte['gh_repo_status'] = status_repo
    if admin_repo:
        werte['gh_repo_admin'] = admin_repo
    ctx.add_init_script('if(!sessionStorage.getItem("init")){sessionStorage.setItem("init","1");'
                        + ''.join(f'localStorage.setItem({json.dumps(k)},{json.dumps(v)});' for k, v in werte.items()) + '}')
    p = ctx.new_page()
    p.fehler = []
    p.on('pageerror', lambda e: p.fehler.append(str(e)))
    p.goto(APP)
    return p


def warte_sync(p, timeout=8000):
    """Wartet, bis der Abgleich fertig ist (Punkt grün oder Fehler)."""
    p.wait_for_function("() => ['ok','fehler'].includes(document.querySelector('#sync').className)", timeout=timeout)
    return p.inner_text('#sync span')


def status_von(repo='test/daten'):
    s = zustand()[repo]
    pfad = f'status/{heute()[:7]}.json'
    return json.loads(s[pfad])['e'] if pfad in s else {}
