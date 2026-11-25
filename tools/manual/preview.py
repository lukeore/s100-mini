"""Rasterise pages of the built manual for review: python tools/manual/preview.py [first [last]] [--dpi N]"""
import os
import sys

import fitz

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PDF = os.path.join(ROOT, 'doc', 'manual', 'S100-Mini_Project_Manual.pdf')
OUT = os.path.join(ROOT, 'doc', 'manual', '.cache', 'preview')
args = [a for a in sys.argv[1:] if not a.startswith('--')]
dpi = int(sys.argv[sys.argv.index('--dpi') + 1]) if '--dpi' in sys.argv else 80
doc = fitz.open(PDF)
first = int(args[0]) if args else 1
last = int(args[1]) if len(args) > 1 else (first if args else doc.page_count)
os.makedirs(OUT, exist_ok=True)
for n in range(first, last + 1):
    doc[n - 1].get_pixmap(dpi=dpi).save(os.path.join(OUT, 'p%02d.png' % n))
print('pages %d-%d of %d -> %s' % (first, last, doc.page_count, OUT))
