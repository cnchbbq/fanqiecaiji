"""Diagnose the top candidate matches for the first N unique PUA glyphs.

Reveals whether the correct character is present in the candidate list and how
the NCC scores rank, to decide if errors are a ranking problem or a fundamental
shape ambiguity.
"""
import urllib.request, re, sys, os
from lxml import html as lxml_html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_decode_text as fd
from fontTools.ttLib import TTFont
import numpy as np
from PIL import ImageFont

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40

dom = os.path.join(os.getcwd(), "dom_test.html")
raw = open(dom, encoding="utf-8", errors="replace").read()
tree = lxml_html.fromstring(raw)
ps = tree.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' muye-reader-content-16 ')]//p")
chapter = "\n".join(p.text_content() for p in ps)
pua_chars = [c for c in chapter if 0xE000 <= ord(c) <= 0xF8FF]
uniq = []
for c in pua_chars:
    if c not in uniq:
        uniq.append(c)
print("unique PUA glyphs in chapter:", len(uniq))

wurl = fd.extract_woff2_url(raw)
wb = urllib.request.urlopen(urllib.request.Request(wurl, headers={"User-Agent": UA}), timeout=30).read()
fhash = re.search(r'/([0-9a-f]+)\.woff2', wurl).group(1)
tpath = fd._woff2_to_ttf(wb)
font = ImageFont.truetype(tpath, fd.FS)
tags = [t[2] for t in fd.REF_FONT_SPECS]
for p in fd.REF_FONT_SPECS:
    fd._build_reference(p[0], p[1], p[2])

for c in uniq[:N]:
    r = fd._analyze(font, c)
    fine, coarse, aspect, ink = r
    _, score, topk = fd._match_one(fine, coarse, ink, aspect, tags)
    print(f"U+{ord(c):04X} ink={ink:.3f} asp={aspect:.3f} score={score:.3f} -> {topk}")

os.remove(tpath)
