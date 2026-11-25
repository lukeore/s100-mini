"""Screenshot the web simulator in use for the project manual (doc/manual/img/simulator.jpg).

Needs Playwright (python -m pip install playwright) and Microsoft Edge; no browser download is used.
Start the simulator first, then run this from the repository root:

  python firmware\\simulator\\serve.py 8765 --no-browser
  python tools\\manual\\shoot_simulator.py [port]

Also writes doc/manual/img/simulator.json: the page size and the box of each labelled element, in
CSS pixels. The manual's callouts on the simulator page are placed from those boxes.
"""
import json
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
IMG = os.path.join(ROOT, 'doc', 'manual', 'img')
PORT = next((int(a) for a in sys.argv[1:] if a.isdigit()), 8765)
W, H = 1600, 1230
LABELLED = ['#chips', '.run', '#seg', '.keys', '#controller', '.tabs', '#tree', '#board', 'fieldset',
            '#readout', '#ma-bar', '#log', '#cmdform', '.quick', '.target']


with sync_playwright() as p:
    browser = p.chromium.launch(channel='msedge', headless=True)
    pg = browser.new_page(viewport={'width': W, 'height': H}, device_scale_factor=2)
    pg.goto('http://localhost:%d/simulator/' % PORT)
    pg.wait_for_selector('#loading', state='hidden', timeout=60000)
    pg.wait_for_timeout(3000)                       # boot: lamp test, version, first function
    for cmd in ('VER?', 'BRI 80', 'FN 2', 'STAT?'):  # a typical session on the CDC#2 console
        pg.fill('#cmd', cmd)
        pg.press('#cmd', 'Enter')
        pg.wait_for_timeout(500)
    pg.fill('#cmd', '')
    pg.evaluate('document.activeElement.blur(); window.scrollTo(0, 0)')
    pg.wait_for_timeout(1500)
    png = os.path.join(IMG, 'simulator.png')
    pg.screenshot(path=png)
    boxes = {}
    for sel in LABELLED:
        bb = pg.query_selector(sel).bounding_box()
        boxes[sel] = [round(bb[k], 1) for k in ('x', 'y', 'width', 'height')]
    browser.close()

Image.open(png).convert('RGB').save(os.path.join(IMG, 'simulator.jpg'), quality=90, optimize=True)
os.remove(png)
with open(os.path.join(IMG, 'simulator.json'), 'w') as f:
    json.dump({'w': W, 'h': H, 'boxes': boxes}, f, indent=1)
print('-> doc/manual/img/simulator.jpg', boxes)
