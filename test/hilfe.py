# Gemeinsame Testhilfen: Server-API ansprechen, Beispieldaten anlegen, angemeldete Seiten öffnen
import json, os, sys, datetime, urllib.request, urllib.error

APP = 'http://localhost:8765/'
API = 'http://localhost:8790'
DBDIR = os.environ.get('AZUBI_DBDIR', 'test/out/db')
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


def api(method, pfad, body=None, token=None, origin=None):
    """Gibt (Status, JSON, Header) zurück, wirft nicht bei HTTP-Fehlern."""
    kopf = {'Content-Type': 'application/json'}
    if token:
        kopf['Authorization'] = 'Bearer ' + token
    if origin:
        kopf['Origin'] = origin
    req = urllib.request.Request(API + pfad, data=json.dumps(body).encode() if body is not None else None, method=method, headers=kopf)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read() or b'{}'), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'{}'), dict(e.headers)


def code():
    return open(os.path.join(DBDIR, 'einrichtungscode.txt')).read().strip()


def heute():
    return datetime.date.today().isoformat()


def tag(n):
    return (datetime.date.today() + datetime.timedelta(days=n)).isoformat()


def montag():
    d = datetime.date.today()
    return (d - datetime.timedelta(days=d.weekday())).isoformat()


ALLE_TAGE = [1, 2, 3, 4, 5, 6, 7]
ADMIN = ('ausbilder', 'ausbilder-passwort')
PW = {'a1': 'anna-passwort', 'a2': 'ben-passwort', 'a3': 'cem-passwort'}
BENUTZER = {'a1': 'anna.test', 'a2': 'ben.beispiel', 'a3': 'cem.muster'}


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


def einrichten():
    s, j, _ = api('POST', '/api/einrichten', {'code': code(), 'benutzer': ADMIN[0], 'passwort': ADMIN[1]})
    assert s == 200, j
    return j['token']


def login(benutzer, passwort):
    s, j, _ = api('POST', '/api/login', {'benutzer': benutzer, 'passwort': passwort})
    assert s == 200, (s, j)
    return j


def seed(daten=None, konten=True):
    """Richtet den frischen Server ein: Ausbilder, Stammdaten, Konten für alle Azubis. Gibt Admin-Token zurück."""
    t = einrichten()
    s, j, _ = api('PUT', '/api/daten', {'daten': daten or beispieldaten(), 'version': 0}, t)
    assert s == 200, j
    if konten:
        for a, pw in PW.items():
            s, j, _ = api('POST', '/api/konto', {'benutzer': BENUTZER[a], 'passwort': pw, 'azubiId': a}, t)
            assert s == 200, j
    return t


def stand(token):
    return api('GET', '/api/stand', token=token)[1]


def seite(browser, benutzer=None, passwort=None, breite=800):
    """Neuer Kontext; mit Benutzer bereits angemeldet."""
    ctx = browser.new_context(viewport={'width': breite, 'height': 1100}, service_workers='block', accept_downloads=True)
    werte = {'api': API}
    if benutzer:
        j = login(benutzer, passwort)
        werte.update({'sitzung': j['token'], 'konto': json.dumps(j['konto'])})
    ctx.add_init_script('if(!sessionStorage.getItem("init")){sessionStorage.setItem("init","1");'
                        + ''.join(f'localStorage.setItem({json.dumps(k)},{json.dumps(v)});' for k, v in werte.items()) + '}')
    p = ctx.new_page()
    p.fehler = []
    p.on('pageerror', lambda e: p.fehler.append(str(e)))
    p.goto(APP)
    return p


def admin_seite(b):
    return seite(b, *ADMIN)


def azubi_seite(b, a):
    return seite(b, BENUTZER[a], PW[a])


def warte_sync(p, timeout=8000):
    """Wartet, bis der Abgleich fertig ist (Punkt grün oder Fehler)."""
    p.wait_for_function("() => ['ok','fehler'].includes(document.querySelector('#sync').className)", timeout=timeout)
    return p.inner_text('#sync span')


def warte_ok(p, timeout=8000):
    p.wait_for_function("document.querySelector('#sync').className === 'ok'", timeout=timeout)


def offline(p, an=True):
    if an:
        p.context.route(API + '/**', lambda r: r.abort())
    else:
        p.context.unroute(API + '/**')
