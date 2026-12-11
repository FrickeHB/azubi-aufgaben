# Erzeugt src/assets/icon-192.png und icon-512.png aus einem SVG (einmalig, Ergebnis liegt im Repo)
import pathlib
from playwright.sync_api import sync_playwright

ZIEL = pathlib.Path(__file__).resolve().parent.parent / 'src' / 'assets'
SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
<rect width="512" height="512" fill="#FF3300"/>
<rect x="136" y="110" width="240" height="300" rx="24" fill="#fff"/>
<rect x="206" y="86" width="100" height="52" rx="14" fill="#fff" stroke="#FF3300" stroke-width="12"/>
<path d="M186 262 l46 46 l96 -104" fill="none" stroke="#FF3300" stroke-width="34" stroke-linecap="round" stroke-linejoin="round"/>
</svg>'''

with sync_playwright() as p:
    b = p.chromium.launch()
    for g in (192, 512):
        s = b.new_page(viewport={'width': g, 'height': g})
        s.set_content(f'<body style="margin:0"><div style="width:{g}px;height:{g}px">{SVG.replace('width="512" height="512"', 'width="100%" height="100%"')}</div></body>')
        s.screenshot(path=str(ZIEL / f'icon-{g}.png'), clip={'x': 0, 'y': 0, 'width': g, 'height': g})
    b.close()
print('ok Icons')
