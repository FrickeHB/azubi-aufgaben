# Baut die App, startet Mock und Webserver frisch und führt alle Tests aus. Aufruf: python test/alle.py
import os, subprocess, sys, time, pathlib, urllib.request

WURZEL = pathlib.Path(__file__).resolve().parent.parent
os.chdir(WURZEL)
(WURZEL / 'test' / 'out').mkdir(parents=True, exist_ok=True)
subprocess.run(['node', 'src/build.js'], check=True, env={**os.environ, 'OUT_DIR': 'test/out/site'})

mock = subprocess.Popen(['node', 'test/ghmock.js'], stdout=subprocess.DEVNULL)
web = subprocess.Popen([sys.executable, '-m', 'http.server', '8765', '-d', 'test/out/site'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for url in ('http://localhost:9099/_state', 'http://localhost:8765/'):
        for _ in range(50):
            try:
                urllib.request.urlopen(url); break
            except Exception:
                time.sleep(0.1)
    fehler = []
    for t in sorted(WURZEL.glob('test/test_*.py')):
        print(f'== {t.name}', flush=True)
        r = subprocess.run([sys.executable, str(t)], cwd=WURZEL, env={**os.environ, 'PYTHONPATH': str(WURZEL / 'test'), 'PYTHONIOENCODING': 'utf-8'})
        if r.returncode:
            fehler.append(t.name)
    print('FEHLER in ' + ', '.join(fehler) if fehler else 'ALLES OK')
    sys.exit(1 if fehler else 0)
finally:
    mock.terminate(); web.terminate()
