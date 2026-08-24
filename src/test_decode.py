"""Validate the font decoder on a real chapter rendered by headless Chrome.

Renders the reader page via Chrome --dump-dom, extracts the body paragraphs,
downloads the woff2, builds/loads the PUA->char map, and prints the decoded text
plus remaining-PUA count.
"""
import urllib.request, subprocess, re, sys, os
from lxml import html as lxml_html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_decode_text as fd

BOOK = "7430423153349757976"
ITEM = "7430423158882042392"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"

url = f"https://fanqienovel.com/reader/{ITEM}?enter_from=page"
dom = os.path.join(os.getcwd(), "dom_test.html")
cmd = (f'"{CHROME}" --headless=old --no-sandbox --disable-gpu '
       f'--disable-dev-shm-usage --virtual-time-budget=8000 '
       f'--dump-dom "{url}" > "{dom}"')
subprocess.run(cmd, shell=True, check=True, timeout=120)
raw = open(dom, encoding="utf-8", errors="replace").read()
tree = lxml_html.fromstring(raw)
ps = tree.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' muye-reader-content-16 ')]//p")
chapter = "\n".join(p.text_content() for p in ps)
print("raw paragraphs:", len(ps), "chars:", len(chapter))

wurl = fd.extract_woff2_url(raw)
print("woff2:", wurl)
wb = urllib.request.urlopen(urllib.request.Request(wurl, headers={"User-Agent": UA}), timeout=30).read()
fhash = re.search(r'/([0-9a-f]+)\.woff2', wurl).group(1)
print("font hash:", fhash, "woff2 bytes:", len(wb))

decoded = fd.decode_text(chapter, wb, fhash)
pua_left = [c for c in decoded if 0xE000 <= ord(c) <= 0xF8FF]
print("\n=== DECODED (first 800 chars) ===")
print(decoded[:800])
print("\nPUA remaining:", len(pua_left), "/ was", len([c for c in chapter if 0xE000 <= ord(c) <= 0xF8FF]))
