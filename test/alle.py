# Baut die App, startet Webserver und für jeden Test einen frischen API-Server mit leerer Datenbank.
# Aufruf: python test/alle.py [name-teil]
import os, subprocess, sys, time, pathlib, shutil, urllib.request

WURZEL = pathlib.Path(__file__).resolve().parent.parent
os.chdir(WURZEL)
OUT = WURZEL / 'test' / 'out'
OUT.mkdir(parents=True, exist_ok=True)
subprocess.run(['node', 'src/build.js'], check=True, env={**os.environ, 'OUT_DIR': 'test/out/site', 'API_URL': 'http://localhost:8790'})


def warten(url):
    for _ in range(100):
        try:
            urllib.request.urlopen(url); return
        except Exception:
            time.sleep(0.1)
    raise SystemExit('nicht erreichbar: ' + url)


web = subprocess.Popen([sys.executable, '-m', 'http.server', '8765', '-d', 'test/out/site'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    warten('http://localhost:8765/')
    fehler = []
    filter_ = sys.argv[1] if len(sys.argv) > 1 else ''
    for t in sorted(WURZEL.glob('test/test_*.py')):
        if filter_ not in t.name:
            continue
        dbdir = OUT / 'db'
        shutil.rmtree(dbdir, ignore_errors=True)
        # Push: Test-Empfänger erlaubt, Erinnerungen sofort fällig (Uhrzeit = jetzt), jeden Tag, Prüfung jede Sekunde
        jetzt = time.strftime('%H:%M', time.localtime(time.time() - 60))
        env = {**os.environ, 'PORT': '8790', 'DB': str(dbdir / 'azubi.db'), 'ORIGINS': 'http://localhost:8765',
               'PUSH_TEST_ZIEL': 'http://127.0.0.1:8799/', 'PUSH_MORGEN': jetzt, 'PUSH_NACHMITTAG': jetzt, 'PUSH_ALLE_TAGE': '1', 'PUSH_TAKT_MS': '500'}
        log = open(OUT / f'server-{t.stem}.log', 'w')
        server = subprocess.Popen(['node', '--disable-warning=ExperimentalWarning', 'server/server.js'], env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            warten('http://localhost:8790/api/gesund')
            print(f'== {t.name}', flush=True)
            r = subprocess.run([sys.executable, str(t)], cwd=WURZEL,
                               env={**os.environ, 'PYTHONPATH': str(WURZEL / 'test'), 'PYTHONIOENCODING': 'utf-8', 'AZUBI_DBDIR': str(dbdir)})
            if r.returncode:
                fehler.append(t.name)
        finally:
            server.terminate(); server.wait(); log.close()
    print('FEHLER in ' + ', '.join(fehler) if fehler else 'ALLES OK')
    sys.exit(1 if fehler else 0)
finally:
    web.terminate()
