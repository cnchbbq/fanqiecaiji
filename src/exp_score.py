"""Sweep VOTE_WEIGHT on known PUA glyphs to pick the best scoring balance.

No Chrome / no map rebuild: reuses cached references and the woff2 URL already
present in dom_test.html.
"""
import urllib.request, re, sys, os
from lxml import html as lxml_html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_decode_text as fd
from fontTools.ttLib import TTFont
from PIL import ImageFont

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

# (pua_hex, expected_char)
TARGETS = [
    ("E436", "了"), ("E41E", "是"), ("E3F2", "要"), ("E4F5", "手"),
    ("E526", "间"), ("E473", "旧"), ("E44A", "说"), ("E3FC", "儿"),
    ("E4F6", "入"), ("E409", "陌"), ("E425", "两"), ("E46A", "没"),
    ("E4C3", "就"), ("E4E7", "自"), ("E488", "声"), ("E4FA", "来"),
]

dom = os.path.join(os.getcwd(), "dom_test.html")
raw = open(dom, encoding="utf-8", errors="replace").read()
wurl = fd.extract_woff2_url(raw)
wb = urllib.request.urlopen(urllib.request.Request(wurl, headers={"User-Agent": UA}), timeout=30).read()
tpath = fd._woff2_to_ttf(wb)
font = ImageFont.truetype(tpath, fd.FS)
tags = [t[2] for t in fd.REF_FONT_SPECS]
for p in fd.REF_FONT_SPECS:
    fd._build_reference(p[0], p[1], p[2])

targets = [(int(h, 16), exp) for h, exp in TARGETS]
weights = [0.0, 0.05, 0.10, 0.15, 0.20]
print("PUA  exp | " + " ".join(f"w={w:<5}" for w in weights))
for cp, exp in targets:
    r = fd._analyze(font, chr(cp))
    fine, coarse, aspect, ink = r
    row = []
    for w in weights:
        fd.VOTE_WEIGHT = w
        c, score, topk = fd._match_one(fine, coarse, ink, aspect, tags)
        ch = chr(c) if c else "?"
        ok = "✓" if ch == exp else " "
        row.append(f"{ch}{ok}({score:.2f})")
    print(f"U+{cp:04X} {exp}  | " + "  ".join(f"{s:<7}" for s in row))
os.remove(tpath)
