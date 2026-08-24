import os, sys, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
import numpy as np

# reuse woff2 from cache? we re-download small
import urllib.request, re
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36'
wurl='https://lf6-awef.bytetos.com/obj/awesome-font/c/dc027189e0ba4cd.woff2'
wb=urllib.request.urlopen(urllib.request.Request(wurl,headers={'User-Agent':UA}),timeout=30).read()
tdir=os.getcwd()
wp=os.path.join(tdir,'_dbg.woff2'); open(wp,'wb').write(wb)
f=TTFont(wp); tp=os.path.join(tdir,'_dbg.ttf')
if 'CFF ' in f: tp=tp[:-4]+'.otf'
f.save(tp); f.close(); os.remove(wp)
print('saved', tp)
ttf=TTFont(tp)
best=ttf['cmap'].getBestCmap()
pua=[c for c in best if 0xE000<=c<=0xF8FF]
print('PUA cmap count:', len(pua), 'sample:', [hex(c) for c in pua[:5]])
gn = ttf.getGlyphName(pua[0])
print('glyph name for', hex(pua[0]), '=', gn)

# PIL render custom
pf=ImageFont.truetype(tp, 50)
for ch in [chr(pua[0]), '中', '一']:
    img=Image.new('L',(64,64),255); d=ImageDraw.Draw(img)
    d.text((32,32),ch,font=pf,fill=0,anchor='mm')
    a=(np.array(img)<128).astype(int)
    print(f'char {ch!r} ink={a.sum()} bbox={Image.fromarray((a*255).astype("uint8")).getbbox()}')

# reference msyh
rf=ImageFont.truetype(r'C:/Windows/Fonts/msyh.ttc',50,index=0)
for ch in ['中','一','的']:
    img=Image.new('L',(64,64),255); d=ImageDraw.Draw(img)
    d.text((32,32),ch,font=rf,fill=0,anchor='mm')
    a=(np.array(img)<128).astype(int)
    print(f'REF {ch!r} ink={a.sum()} bbox={Image.fromarray((a*255).astype("uint8")).getbbox()}')
os.remove(tp)
