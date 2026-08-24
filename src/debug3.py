import os, sys, io, urllib.request, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
import font_decode_text as fd

# rebuild reference in-memory (don't use cache) to compare
chars, feats, inks = fd._build_reference()
print("ref chars:", chars.shape, "feats:", feats.shape, "ink range:", inks.min(), inks.max())
# inspect char 一 (0x4E00) and 中 (0x4E2D)
for target in (0x4E00, 0x4E2D, 0x7684):
    idx = np.where(chars == target)[0]
    if len(idx):
        i = idx[0]
        print(f"ref {chr(target)} ink={inks[i]:.3f} feat_sum={feats[i].sum()}")
    else:
        print(f"ref {chr(target)} NOT in index")

# now custom font
wurl='https://lf6-awef.bytetos.com/obj/awesome-font/c/dc027189e0ba4cd.woff2'
wb=urllib.request.urlopen(urllib.request.Request(wurl,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read()
tpath=fd._woff2_to_ttf(wb)
pf=ImageFont.truetype(tpath, fd.FS)
ttf=TTFont(tpath)
best=ttf['cmap'].getBestCmap()
pua=[c for c in best if fd.PUA_MIN<=c<=fd.PUA_MAX]
print("\ncustom PUA count:", len(pua))
for cp in pua[:6]:
    arr = fd._glyph_norm(pf, chr(cp))
    if arr is None:
        print(hex(cp), "blank"); continue
    print(hex(cp), "ink=%.3f"%arr.mean(), "sum=%d"%arr.sum())
    chars, feats, inks = fd._reference
    ink = float(arr.mean())
    mask = (inks >= ink-0.18) & (inks <= ink+0.18)
    if mask.sum()==0: mask = slice(None)
    cand = feats[mask]
    dist = (cand != arr).sum(axis=1)
    order = dist.argsort()[:5].tolist()
    idxs = np.where(mask)[0].tolist()
    top5 = []
    for k in range(5):
        gi = idxs[order[k]]
        cint = int(chars[gi].item())
        top5.append((chr(cint), int(dist[order[k]])))
    print("   top5:", top5)
    rc = fd._match_char(arr, ink)
    print("   -> matched", repr(chr(rc)))
ttf.close(); os.remove(tpath)
