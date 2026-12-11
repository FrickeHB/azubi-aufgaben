# Konflikt: zwei Ausbilder-Geräte ändern gleichzeitig die Stammdaten
from playwright.sync_api import sync_playwright
from hilfe import *

t_admin = seed()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    a = admin_seite(b); warte_sync(a)
    c = admin_seite(b); warte_sync(c)
    for x in (a, c):
        x.click('nav [data-v=aufgaben]')

    def neue_aufgabe(p, titel):
        p.click('#v-aufgaben button.haupt'); p.fill('#a-titel', titel); p.click('#dlg [data-x=ok]')

    offline(c)
    neue_aufgabe(a, 'Hof kehren'); warte_ok(a)
    neue_aufgabe(c, 'Fenster putzen')
    offline(c, False)
    c.click('#sync'); warte_sync(c)
    ok(c.is_visible('text=Auf dem Server liegt ein anderer Stand'), 'Konflikt-Banner erscheint')
    titel = [x['titel'] for x in stand(t_admin)['daten']['aufgaben']]
    ok('Fenster putzen' not in titel and 'Hof kehren' in titel, 'nichts überschrieben')
    c.click('[data-act=konflikt-server]'); warte_ok(c)
    ok('Hof kehren' in c.inner_text('#v-aufgaben') and 'Fenster' not in c.inner_text('#v-aufgaben'), 'Server-Stand übernommen')

    offline(c)
    neue_aufgabe(a, 'Spinde aufräumen'); warte_ok(a)
    neue_aufgabe(c, 'Fenster putzen')
    offline(c, False)
    c.click('#sync'); warte_sync(c)
    c.click('[data-act=konflikt-geraet]'); warte_ok(c)
    titel = [x['titel'] for x in stand(t_admin)['daten']['aufgaben']]
    ok('Fenster putzen' in titel and 'Spinde aufräumen' not in titel, 'Gerätestand gespeichert: ' + str(titel))
    ok(not c.is_visible('#banner .banner'), 'Banner weg')
    ok(not a.fehler and not c.fehler, 'keine JS-Fehler ' + ' | '.join(a.fehler + c.fehler))
    b.close()
ende()
