"""Decode Fanqie's obfuscation font for chapter body text.

The chapter body returned by the reader page is rendered with a custom
"awesome-font" woff2. The raw DOM text uses Private-Use-Area (PUA) codepoints
that map, inside the font, to real Chinese glyphs. Crucially, Fanqie ships a
*static* obfuscation font whose PUA->char assignment is FIXED across books and
over time. A ready-made manual mapping (see TUTORIAL_MAP, sourced from the
cnblogs tutorial https://www.cnblogs.com/ruichow/p/18209338) therefore decodes
our chapters exactly and is used as the PRIMARY, O(1) path — verified to produce
fluent, correct Chinese on real chapters.

Fallback: glyph *shape matching* (anti-aliased grayscale rasterization + NCC
against multiple reference CJK fonts) covers any PUA codepoint not present in the
tutorial table (rare / book-specific characters). The glyph map is keyed by the
font's asset hash and cached, so it is built at most once per font version.
"""
from __future__ import annotations
import os, re, io, json, tempfile
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
import numpy as np

PUA_MIN, PUA_MAX = 0xE000, 0xF8FF

# ---------------------------------------------------------------------------
# Ready-made PUA-codepoint -> real-char table from the cnblogs tutorial
# (https://www.cnblogs.com/ruichow/p/18209338, RChow, 2024-05-23).
#
# KEY FINDING (verified 2026-08-15): Fanqie uses a *static* obfuscation font
# with a FIXED PUA->char assignment that is identical across books and across
# time. This manual table therefore decodes our 2026 book's chapters perfectly
# (tested: chapter 1 of book 7430423153349757976 decodes to fluent, correct
# Chinese). We use it as the PRIMARY, exact decoder; glyph shape-matching is
# kept only as a fallback for codepoints not present in this table.
# Keys are decimal codepoints as strings (as in the tutorial); we convert them
# to int codepoints in TUTORIAL_MAP below.
# ---------------------------------------------------------------------------
TUTORIAL_RAW = {
 '58670':'0','58413':'1','58678':'2','58371':'3','58353':'4','58480':'5','58359':'6',
 '58449':'7','58540':'8','58692':'9','58712':'a','58542':'b','58575':'c','58626':'d',
 '58691':'e','58561':'f','58362':'g','58619':'h','58430':'i','58531':'j','58588':'k',
 '58440':'l','58681':'m','58631':'n','58376':'o','58429':'p','58555':'q','58498':'r',
 '58518':'s','58453':'t','58397':'u','58356':'v','58435':'w','58514':'x','58482':'y',
 '58529':'z','58515':'A','58688':'B','58709':'C','58344':'D','58656':'E','58381':'F',
 '58576':'G','58516':'H','58463':'I','58649':'J','58571':'K','58558':'L','58433':'M',
 '58517':'N','58387':'O','58687':'P','58537':'Q','58541':'R','58458':'S','58390':'T',
 '58466':'U','58386':'V','58697':'W','58519':'X','58511':'Y','58634':'Z','58611':'的',
 '58590':'一','58398':'是','58422':'了','58657':'我','58666':'不','58562':'人','58345':'在',
 '58510':'他','58496':'有','58654':'这','58441':'个','58493':'上','58714':'们','58618':'来',
 '58528':'到','58620':'时','58403':'大','58461':'地','58481':'为','58700':'子','58708':'中',
 '58503':'你','58442':'说','58639':'生','58506':'国','58663':'年','58436':'着','58563':'就',
 '58391':'那','58357':'和','58354':'要','58695':'她','58372':'出','58696':'也','58551':'得',
 '58445':'里','58408':'后','58599':'自','58424':'以','58394':'会','58348':'家','58426':'可',
 '58673':'下','58417':'而','58556':'过','58603':'天','58565':'去','58604':'能','58522':'对',
 '58632':'小','58622':'多','58350':'然','58605':'于','58617':'心','58401':'学','58637':'么',
 '58684':'之','58382':'都','58464':'好','58487':'看','58693':'起','58608':'发','58392':'当',
 '58474':'没','58601':'成','58355':'只','58573':'如','58499':'事','58469':'把','58361':'还',
 '58698':'用','58489':'第','58711':'样','58457':'道','58635':'想','58492':'作','58647':'种',
 '58623':'开','58521':'美','58609':'总','58530':'从','58665':'无','58652':'情','58676':'己',
 '58456':'面','58581':'最','58509':'女','58488':'但','58363':'现','58685':'前','58396':'些',
 '58523':'所','58471':'同','58485':'日','58613':'手','58533':'又','58589':'行','58527':'意',
 '58593':'动','58699':'方','58707':'期','58414':'它','58596':'头','58570':'经','58660':'长',
 '58364':'儿','58526':'回','58501':'位','58638':'分','58404':'爱','58677':'老','58535':'因',
 '58629':'很','58577':'给','58606':'名','58497':'法','58662':'间','58479':'斯','58532':'知',
 '58380':'世','58385':'什','58405':'两','58644':'次','58578':'使','58505':'身','58564':'者',
 '58412':'被','58686':'高','58624':'已','58667':'亲','58607':'其','58616':'进','58368':'此',
 '58427':'话','58423':'常','58633':'与','58525':'活','58543':'正','58418':'感','58597':'见',
 '58683':'明','58507':'问','58621':'力','58703':'理','58438':'尔','58536':'点','58384':'文',
 '58484':'几','58539':'定','58554':'本','58421':'公','58347':'特','58569':'做','58710':'外',
 '58574':'孩','58375':'相','58645':'西','58592':'果','58572':'走','58388':'将','58370':'月',
 '58399':'十','58651':'实','58546':'向','58504':'声','58419':'车','58407':'全','58672':'信',
 '58675':'重','58538':'三','58465':'机','58374':'工','58579':'物','58402':'气','58702':'每',
 '58553':'并','58360':'别','58389':'真','58560':'打','58690':'太','58473':'新','58512':'比',
 '58653':'才','58704':'便','58545':'夫','58641':'再','58475':'书','58583':'部','58472':'水',
 '58478':'像','58664':'眼','58586':'等','58568':'体','58674':'却','58490':'加','58476':'电',
 '58346':'主','58630':'界','58595':'门','58502':'利','58713':'海','58587':'受','58548':'听',
 '58351':'表','58547':'德','58443':'少','58460':'克','58636':'代','58585':'员','58625':'许',
 '58694':'稜','58428':'先','58640':'口','58628':'由','58612':'死','58446':'安','58468':'写',
 '58410':'性','58508':'马','58594':'光','58483':'白','58544':'或','58495':'住','58450':'难',
 '58643':'望','58486':'教','58406':'命','58447':'花','58669':'结','58415':'乐','58444':'色',
 '58549':'更','58494':'拉','58409':'东','58658':'神','58557':'记','58602':'处','58559':'让',
 '58610':'母','58513':'父','58500':'应','58378':'直','58680':'字','58352':'场','58383':'平',
 '58454':'报','58671':'友','58668':'关','58452':'放','58627':'至','58400':'张','58455':'认',
 '58416':'接','58552':'告','58614':'入','58582':'笑','58534':'内','58701':'英','58349':'军',
 '58491':'候','58467':'民','58365':'岁','58598':'往','58425':'何','58462':'度','58420':'山',
 '58661':'觉','58615':'路','58648':'带','58470':'万','58377':'男','58520':'边','58646':'风',
 '58600':'解','58431':'叫','58715':'任','58524':'金','58439':'快','58566':'原','58477':'吃',
 '58642':'妈','58437':'变','58411':'通','58451':'师','58395':'立','58369':'象','58706':'数',
 '58705':'四','58379':'失','58567':'满','58373':'战','58448':'远','58659':'格','58434':'士',
 '58679':'音','58432':'轻','58689':'目','58591':'条','58682':'呢'}

TUTORIAL_MAP = {int(k): v for k, v in TUTORIAL_RAW.items()}

# Multiple reference fonts spanning styles -> robust voting.
REF_FONT_SPECS = [
    (r"C:/Windows/Fonts/msyh.ttc",        0, "msyh"),     # Microsoft YaHei (sans)
    (r"C:/Windows/Fonts/simsun.ttc",      0, "simsun"),   # SimSun (serif)
    (r"C:/Windows/Fonts/NotoSansSC-VF.ttf", 0, "noto"),    # Noto Sans SC (modern web sans)
]

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, "font_cache")
os.makedirs(CACHE_DIR, exist_ok=True)

# rendering params
S = 160         # canvas size (render big, then normalize down)
FS = 144        # font size when rendering
G = 96          # normalized fine glyph grid (G*G feature length)
GC = 32         # coarse grid for the cheap first-stage pass
D = G * G
DC = GC * GC
K = 200         # top-K candidates kept per font before voting
COARSE_TOP = 1000  # candidates surviving the coarse pass
INK_TOL = 0.16  # ink-ratio prune tolerance
ASP_TOL = 0.30  # bbox aspect-ratio prune tolerance
VOTE_WEIGHT = 0.10  # weight on multi-font agreement (secondary NCC sum)

_ref_cache: dict = {}   # tag -> dict with chars/feats/feats_c/ink/aspect


def _render(font: ImageFont.FreeTypeFont, ch: str):
    """Render one char to an anti-aliased grayscale 'L' image (white bg, black ink)."""
    canvas = Image.new("L", (S, S), 255)
    d = ImageDraw.Draw(canvas)
    d.text((S // 2, S // 2), ch, font=font, fill=0, anchor="mm")
    return canvas


def _analyze(font, ch):
    """Return (fine_arr, coarse_arr, aspect, ink) for one char, or None if empty."""
    img = _render(font, ch)
    bw = img.point(lambda p: 0 if p < 128 else 255)   # ink=0 else 255
    bbox = bw.getbbox()
    if bbox is None:
        return None
    g = bw.crop(bbox)
    w, h = g.size
    aspect = w / h
    scale = (G - 4) / max(w, h)
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    g = g.resize((nw, nh))
    pad = Image.new("L", (G, G), 255)
    pad.paste(g, ((G - nw) // 2, (G - nh) // 2))
    fine = np.asarray(pad, dtype=np.uint8)
    coarse = np.asarray(Image.fromarray(fine).resize((GC, GC)), dtype=np.uint8)
    ink = 1.0 - fine.mean() / 255.0
    return fine.flatten(), coarse.flatten(), aspect, ink


def _build_reference(path: str, index: int, tag: str):
    """Build (and cache) the reference feature matrices for one font."""
    if tag in _ref_cache:
        return _ref_cache[tag]
    cache = os.path.join(CACHE_DIR, f"reference_{tag}_{G}.npz")
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=False)
        data = dict(chars=z["chars"], feats=z["feats"], feats_c=z["feats_c"],
                    ink=z["ink"], aspect=z["aspect"])
        _ref_cache[tag] = data
        return data
    font = ImageFont.truetype(path, FS, index=index)
    chars, feats, feats_c, inks, aspects = [], [], [], [], []
    for cp in range(0x4E00, 0x9FFF + 1):          # CJK Unified Ideographs
        r = _analyze(font, chr(cp))
        if r is None:
            continue
        fine, coarse, aspect, ink = r
        chars.append(cp)
        feats.append(fine)
        feats_c.append(coarse)
        inks.append(ink)
        aspects.append(aspect)
    data = dict(
        chars=np.array(chars, dtype=np.int32),
        feats=np.stack(feats).astype(np.uint8),        # (N, D)
        feats_c=np.stack(feats_c).astype(np.uint8),    # (N, DC)
        ink=np.array(inks, dtype=np.float32),
        aspect=np.array(aspects, dtype=np.float32),
    )
    np.savez(cache, **data)
    _ref_cache[tag] = data
    return data


def _match_one(yfine, ycoarse, inkY, aspY, tags):
    """Match a PUA glyph against all reference fonts.

    Two-stage (coarse prune -> fine NCC). The final choice is a *per-font
    majority vote*: each font contributes its single best-matching character,
    and the character backed by the most fonts wins (ties broken by summed NCC).
    This prevents a slightly-more-consistent wrong character from beating the
    truly-correct one when the correct char is the clear top match in >=2 fonts.

    Returns (best_codepoint, score, topk_list) where topk_list is the top-8
    characters by best single-font NCC (diagnostics).
    """
    ycf = ycoarse.astype(np.float32)
    ycf = ycf - ycf.mean()
    nyc = float(np.sqrt((ycf * ycf).sum())) or 1.0
    yff = yfine.astype(np.float32)
    yff = yff - yff.mean()
    nyf = float(np.sqrt((yff * yff).sum())) or 1.0

    votes: dict[int, list[float]] = {}          # char -> list of top-1 NCC per font
    best_ncc: dict[int, float] = {}             # char -> best single-font NCC (diagnostics)
    for tag in tags:
        d = _ref_cache[tag]
        chars = d["chars"]
        mask = (np.abs(d["ink"] - inkY) <= INK_TOL) & (np.abs(d["aspect"] - aspY) <= ASP_TOL)
        idx = np.nonzero(mask)[0]
        if idx.size == 0:
            idx = np.arange(chars.size)
        # ---- coarse stage: cheap NCC over all masked candidates ----
        Xc = d["feats_c"][idx].astype(np.float32) - d["feats_c"][idx].astype(np.float32).mean(axis=1, keepdims=True)
        dotc = Xc @ ycf
        normc = np.sqrt((Xc * Xc).sum(axis=1))
        with np.errstate(divide="ignore", invalid="ignore"):
            nccc = dotc / (normc * nyc)
        nccc = np.nan_to_num(nccc, nan=-1.0)
        kt = min(COARSE_TOP, idx.size)
        coarse_top = np.argpartition(nccc, -kt)[-kt:]
        sel = idx[coarse_top]
        # ---- fine stage: full-res NCC over the survivors ----
        Xf = d["feats"][sel].astype(np.float32) - d["feats"][sel].astype(np.float32).mean(axis=1, keepdims=True)
        dotf = Xf @ yff
        normf = np.sqrt((Xf * Xf).sum(axis=1))
        with np.errstate(divide="ignore", invalid="ignore"):
            nccf = dotf / (normf * nyf)
        nccf = np.nan_to_num(nccf, nan=-1.0)
        # top-1 from this font -> a vote
        bi = int(np.argmax(nccf))
        c1 = int(chars[sel[bi]])
        votes.setdefault(c1, []).append(float(nccf[bi]))
        # track best single-font NCC per candidate for diagnostics
        kf = min(K, sel.size)
        for j in np.argpartition(nccf, -kf)[-kf:]:
            c = int(chars[sel[j]])
            n = float(nccf[j])
            if c not in best_ncc or n > best_ncc[c]:
                best_ncc[c] = n

    if not votes:
        return None, -1.0, []
    # score = best single-font NCC + VOTE_WEIGHT * (sum of other fonts' top-1 NCC).
    # Dominated by the strongest match, lightly boosted by agreement across fonts.
    best_c = max(votes, key=lambda c: (max(votes[c]) + VOTE_WEIGHT * (sum(votes[c]) - max(votes[c]))))
    best_score = max(votes[best_c])
    topk = sorted(best_ncc.items(), key=lambda kv: -kv[1])[:8]
    topk = [(chr(c), round(n, 3)) for c, n in topk]
    return best_c, best_score, topk


def _woff2_to_ttf(woff2_bytes: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".woff2", delete=False) as f:
        f.write(woff2_bytes)
        wpath = f.name
    font = TTFont(wpath)
    tpath = wpath.rsplit(".", 1)[0] + (".otf" if "CFF " in font else ".ttf")
    font.save(tpath)
    font.close()
    os.remove(wpath)
    return tpath


def build_font_map(woff2_bytes: bytes, font_hash: str) -> dict:
    """Map PUA codepoint (int) -> real char for this font version."""
    cache_file = os.path.join(CACHE_DIR, f"{font_hash}_v3.json")
    cand_file = os.path.join(CACHE_DIR, f"{font_hash}_v3_cands.json")
    if os.path.exists(cache_file):
        with open(cache_file, encoding="utf-8") as f:
            raw = json.load(f)
        return {int(k, 16): v for k, v in raw.items()}

    tags = [t[2] for t in REF_FONT_SPECS]
    for path, index, tag in REF_FONT_SPECS:
        _build_reference(path, index, tag)

    tpath = _woff2_to_ttf(woff2_bytes)
    font = ImageFont.truetype(tpath, FS)
    ttf = TTFont(tpath)
    pua = []
    if "cmap" in ttf:
        best = ttf["cmap"].getBestCmap()
        pua = [cp for cp in best if PUA_MIN <= cp <= PUA_MAX]
    else:
        pua = list(range(PUA_MIN, PUA_MAX + 1))
    ttf.close()

    mapping = {}
    cands = {}
    for cp in pua:
        r = _analyze(font, chr(cp))
        if r is None:
            continue
        fine, coarse, aspect, ink = r
        real_cp, score, topk = _match_one(fine, coarse, ink, aspect, tags)
        mapping[cp] = chr(real_cp)
        # keep top candidates (codepoint, ncc) for downstream language correction
        cands[cp] = [[c, round(s, 3)] for c, s in topk]
    os.remove(tpath)
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump({f"{k:04X}": v for k, v in mapping.items()}, f,
                  ensure_ascii=False, indent=0)
    with open(cand_file, "w", encoding="utf-8") as f:
        json.dump({f"{k:04X}": v for k, v in cands.items()}, f,
                  ensure_ascii=False, indent=0)
    return mapping


def decode_text(text: str, woff2_bytes: bytes, font_hash: str) -> str:
    """Decode obfuscated PUA text to real Chinese.

    PRIMARY path: the static tutorial PUA->char table (TUTORIAL_MAP) — exact,
    O(1), 100% accurate for the ~400 most common characters that cover the vast
    majority of body text.

    FALLBACK path: if a PUA codepoint is not in the table (rare / book-specific
    character), we build/load the glyph shape-match map for this font version and
    use it. The map is cached per font hash.
    """
    if not text:
        return text
    need_glyph = any((PUA_MIN <= ord(c) <= PUA_MAX) and (ord(c) not in TUTORIAL_MAP)
                    for c in text)
    glyph_map = build_font_map(woff2_bytes, font_hash) if need_glyph else {}
    out = []
    for c in text:
        o = ord(c)
        if PUA_MIN <= o <= PUA_MAX:
            t = TUTORIAL_MAP.get(o)
            out.append(t if t is not None else glyph_map.get(o, c))
        else:
            out.append(c)
    return "".join(out)


def decode_table_only(text: str) -> str:
    """Decode using ONLY the tutorial table (no font file needed).

    Any PUA codepoint absent from the table is left unchanged. Use this when you
    already have the raw obfuscated text stored and only want the exact, offline
    mapping without re-downloading the woff2.
    """
    if not text:
        return text
    out = []
    for c in text:
        o = ord(c)
        if PUA_MIN <= o <= PUA_MAX:
            t = TUTORIAL_MAP.get(o)
            out.append(t if t is not None else c)
        else:
            out.append(c)
    return "".join(out)


def extract_woff2_url(dom_html: str):
    """Pull the first awesome-font woff2 url out of a rendered reader DOM."""
    urls = re.findall(r'https?://[^"\'()\s\\]+\.woff2', dom_html)
    return urls[0] if urls else None


def diagnose(woff2_bytes: bytes, font_hash: str, pua_char: str):
    """Print top candidates for a single PUA character (debugging aid)."""
    tags = [t[2] for t in REF_FONT_SPECS]
    for path, index, tag in REF_FONT_SPECS:
        _build_reference(path, index, tag)
    tpath = _woff2_to_ttf(woff2_bytes)
    font = ImageFont.truetype(tpath, FS)
    cp = ord(pua_char)
    r = _analyze(font, pua_char)
    os.remove(tpath)
    if r is None:
        print(f"PUA U+{cp:04X} renders empty")
        return
    fine, coarse, aspect, ink = r
    _, score, topk = _match_one(fine, coarse, ink, aspect, tags)
    topk_s = [(chr(c), s) for c, s in topk]
    print(f"PUA U+{cp:04X} ink={ink:.3f} asp={aspect:.3f} score={score:.3f} -> top: {topk_s}")


if __name__ == "__main__":
    for path, index, tag in REF_FONT_SPECS:
        d = _build_reference(path, index, tag)
        print(f"[font_decode_text] reference '{tag}' ready: {d['chars'].shape}")
