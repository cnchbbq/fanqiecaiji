"""Phase 5.1: 面向网文作者的番茄小说榜单分析看板（自包含、内联 ECharts、零外部网络依赖）。

从 SQLite 聚合数据，产出 reports/<date>_dashboard.html。图表改用 Apache ECharts（百度/Apache 出品）
渲染，暗色主题、可缩放、悬浮 tooltip；ECharts 源码内联进 HTML，保证离线 / 预览可直接打开。

作者向模块：
  - 赛道机会矩阵（蓝海识别）：竞争度(新书榜书数) × 机会度(阅读榜篇均在读) × 规模(总在读)
  - 标题 / 开篇范式：按性别的高频标题片段 + 命名/开篇建议 + (tags 补采后)题材标签云
  - 跨日趋势动量：排名攀升/掉队书榜 + 升温最快赛道（需 ≥2 日数据，单日显示占位）

运行:  python src/report.py [--date YYYY-MM-DD] [--db fanqie_rank.db]
"""

import argparse
import json
import os
import re
import shutil
import sqlite3
import html
import sys
from datetime import datetime
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import store  # noqa: E402

CHANNEL_NAME = {0: "女频", 1: "男频"}
RANK_TYPE_NAME = {1: "新书榜", 2: "阅读榜"}
CH_COLOR = {0: "#ff7eb6", 1: "#2dd4bf"}
RT_ALPHA = {1: 0.55, 2: 1.0}
ECHARTS_SRC = os.path.join(ROOT, "assets", "echarts.min.js")

STOP = set("的了他和她与你了我你人在是小不这就一中大上地到时也说要有就出会家年得之子们下而之来去对自之以能过都也后，。、！？：；（）()—■")


# ---------- 数值格式化 ----------
def fmt_num(n):
    if n is None:
        return "-"
    n = float(n)
    if n >= 1e8:
        return f"{n/1e8:.2f}亿"
    if n >= 1e4:
        return f"{n/1e4:.1f}万"
    return f"{int(n)}"


def fmt_full(n):
    return f"{int(n):,}"


def esc(s):
    return html.escape(str(s)) if s is not None else ""


def _rgba(hexcolor, a):
    hexcolor = hexcolor.lstrip("#")
    r, g, b = int(hexcolor[0:2], 16), int(hexcolor[2:4], 16), int(hexcolor[4:6], 16)
    return f"rgba({r},{g},{b},{a})"


# ---------- 作者向派生指标 ----------
def ngrams_titles(titles, topn=15):
    c = Counter()
    for t in titles:
        t = t or ""
        for i in range(len(t) - 1):
            bg = t[i:i + 2]
            if all('一' <= x <= '鿿' for x in bg) and not any(ch in STOP for ch in bg):
                c[bg] += 1
    return c.most_common(topn)


def build_opportunity(rows):
    agg = {}
    for r in rows:
        ch, cat, rt = r["channel"], r["cat_name"], r["rank_type"]
        key = (ch, cat)
        d = agg.setdefault(key, {"new": 0, "read_n": 0, "read_sum": 0})
        if rt == 1:
            d["new"] += 1
        elif rt == 2:
            d["read_n"] += 1
            d["read_sum"] += r["readers"] or 0
    out = []
    for (ch, cat), d in agg.items():
        avg = d["read_sum"] / d["read_n"] if d["read_n"] else 0
        ratio = avg / (d["new"] or 1)
        out.append({"ch": ch, "cat": cat, "comp": d["new"], "opp": avg,
                    "scale": d["read_sum"], "ratio": ratio})
    return out


def build_title_patterns(rows):
    res = {}
    for ch in (0, 1):
        titles = [r["title"] for r in rows if r["channel"] == ch and r["title"]]
        res[ch] = ngrams_titles(titles, 15)
    return res


def build_tags_cloud(rows):
    cat_tags = {}
    any_tag = False
    for r in rows:
        raw = r.get("tags")
        if isinstance(raw, str):
            try:
                tg = json.loads(raw)
            except Exception:
                tg = []
        else:
            tg = raw or []
        if not tg:
            continue
        any_tag = True
        key = (r["channel"], r["cat_name"])
        cat_tags.setdefault(key, Counter()).update(tg)
    if not any_tag:
        return None
    out = {}
    for key, c in cat_tags.items():
        out[f"{CHANNEL_NAME[key[0]]}·{key[1]}"] = c.most_common(8)
    return out


def compute_momentum(con, dates):
    if len(dates) < 2:
        return None
    today, yest = dates[-1], dates[-2]
    cur = con.cursor()
    rows_t = cur.execute(
        "SELECT channel,rank_type,cat_id,cat_name,book_id,title,rank_pos,readers "
        "FROM rank_daily WHERE crawl_date=?", (today,)).fetchall()
    rows_y = cur.execute(
        "SELECT channel,rank_type,cat_id,book_id,rank_pos,readers "
        "FROM rank_daily WHERE crawl_date=?", (yest,)).fetchall()
    ymap = {(r[0], r[1], r[2], r[3]): (r[4], r[5]) for r in rows_y}
    books = []
    cat_delta = {}
    for r in rows_t:
        ch, rt, cid, cat, bid, title, rpos, rd = r
        key = (ch, rt, cid, bid)
        if key not in ymap:
            continue
        ypos, yrd = ymap[key]
        delta = ypos - rpos
        rddelta = rd - yrd
        books.append({"title": title, "ch": ch, "rt": rt, "cat": cat,
                      "delta": delta, "rddelta": rddelta, "rpos": rpos})
        cat_delta.setdefault((ch, rt, cid, cat), []).append(delta)
    horses = sorted([b for b in books if b["delta"] and b["delta"] > 0],
                    key=lambda b: b["delta"], reverse=True)[:12]
    falls = sorted([b for b in books if b["delta"] and b["delta"] < 0],
                   key=lambda b: b["delta"])[:12]
    cats = sorted(((k[0], k[1], k[2], k[3], sum(v) / len(v)) for k, v in cat_delta.items()),
                  key=lambda x: x[4], reverse=True)
    return {"horses": horses, "falls": falls, "cats": cats}


# ---------- 数据加载 ----------
def load(db_path, date=None):
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    dates = [r[0] for r in cur.execute("SELECT DISTINCT crawl_date FROM rank_daily ORDER BY crawl_date")]
    if not dates:
        raise SystemExit("rank_daily 无数据")
    if date and date in dates:
        sel = date
    else:
        sel = dates[-1]
    rows = cur.execute(
        """SELECT channel, rank_type, cat_id, cat_name, rank_pos, book_id, title, author,
                  readers, word_count, status, tags, latest_chapter
           FROM rank_daily WHERE crawl_date=?""",
        (sel,),
    ).fetchall()
    rows = [dict(r) for r in rows]
    return dates, sel, rows, con


def _hist_data(values, bins=24):
    import math
    vals = [v for v in values if v and v > 0]
    if not vals:
        return {"edges": [], "counts": []}
    lo, hi = min(vals), max(vals)
    log_lo, log_hi = math.log10(lo), math.log10(hi)
    edges = [10 ** (log_lo + (log_hi - log_lo) * i / bins) for i in range(bins + 1)]
    counts = [0] * bins
    for v in vals:
        lv = math.log10(v)
        idx = min(bins - 1, int((lv - log_lo) / (log_hi - log_lo) * bins))
        counts[idx] += 1
    return {"edges": [int(round(e)) for e in edges], "counts": counts}


def build_payload(dates, sel, rows, con):
    total_readers = sum(r["readers"] or 0 for r in rows)
    total_books = len(rows)
    board_keys = {(r["channel"], r["rank_type"], r["cat_id"]) for r in rows}
    boards = len(board_keys)

    # 4 段
    seg = {}
    for r in rows:
        k = (r["channel"], r["rank_type"])
        seg.setdefault(k, {"n": 0, "readers": 0})
        seg[k]["n"] += 1
        seg[k]["readers"] += r["readers"] or 0
    seg_data = []
    for ch in (0, 1):
        for rt in (1, 2):
            d = seg.get((ch, rt), {"n": 0, "readers": 0})
            seg_data.append({
                "label": f"{CHANNEL_NAME[ch]}·{RANK_TYPE_NAME[rt]}",
                "value": d["readers"], "color": _rgba(CH_COLOR[ch], RT_ALPHA[rt]),
                "sub": f"{d['n']} 本",
            })

    def cat_agg(rt):
        agg = {}
        for r in rows:
            if r["rank_type"] != rt:
                continue
            key = (r["channel"], r["cat_name"])
            a = agg.setdefault(key, {"readers": 0, "n": 0})
            a["readers"] += r["readers"] or 0
            a["n"] += 1
        out = []
        for (ch, cat), a in agg.items():
            out.append({"name": f"{cat}（{CHANNEL_NAME[ch]}）", "value": a["readers"], "ch": ch})
        out.sort(key=lambda x: x["value"], reverse=True)
        return out[:15]

    cat_read = cat_agg(2)
    cat_new = cat_agg(1)

    top_books = sorted(rows, key=lambda r: r["readers"] or 0, reverse=True)[:50]
    top50 = [{
        "name": (r["title"] or "?"), "value": r["readers"] or 0,
        "color": CH_COLOR[r["channel"]],
        "extra": f"{CHANNEL_NAME[r['channel']]}·{RANK_TYPE_NAME[r['rank_type']]}·{r['cat_name']}",
    } for r in top_books]

    wc = [r["word_count"] for r in rows if (r["word_count"] or 0) > 0]
    hist = _hist_data(wc, 24)
    scatter = [[r["word_count"] or 0, r["readers"] or 0, r["channel"]]
               for r in rows if (r["word_count"] or 0) > 0 and (r["readers"] or 0) > 0]

    table_rows = [
        [r["rank_pos"], r["book_id"], r["title"] or "?", r["author"] or "?",
         r["readers"] or 0, r["word_count"] or 0, r["channel"], r["rank_type"],
         r["cat_id"], r["cat_name"], store.derive_is_complete(r.get("latest_chapter"))]
        for r in rows]

    cats = sorted({(r["channel"], r["rank_type"], r["cat_id"], r["cat_name"]) for r in rows})

    # ---- 作者向派生 ----
    opportunity = build_opportunity(rows)
    scales = [o["scale"] for o in opportunity] or [0]
    smin, smax = min(scales), max(scales)
    for o in opportunity:
        o["size"] = 10 + 30 * (((o["scale"] - smin) / (smax - smin)) ** 0.5) if smax > smin else 14
    comps = [o["comp"] for o in opportunity] or [0]
    opps = [o["opp"] for o in opportunity] or [0]
    opp_med = [sorted(comps)[len(comps) // 2], sorted(opps)[len(opps) // 2]]
    opp_top = sorted(opportunity, key=lambda o: o["ratio"], reverse=True)[:10]
    opp_top = [{"cat": o["cat"], "ch": o["ch"], "ratio": round(o["ratio"]),
                "opp": int(o["opp"]), "comp": o["comp"]} for o in opp_top]

    title_patterns = build_title_patterns(rows)
    title_f = [{"name": k, "value": v} for k, v in title_patterns.get(0, [])]
    title_m = [{"name": k, "value": v} for k, v in title_patterns.get(1, [])]
    tags_cloud = build_tags_cloud(rows)

    read_rows = [r for r in rows if r["rank_type"] == 2]
    complete = sum(store.derive_is_complete(r.get("latest_chapter")) for r in read_rows)
    complete_rate = (complete / len(read_rows) * 100) if read_rows else 0

    momentum = compute_momentum(con, dates)
    multi = len(dates) >= 2

    payload = {
        "dates": dates, "date": sel,
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total_readers": total_readers, "total_books": total_books,
        "boards": boards, "avg_word": int(sum(wc) / len(wc)) if wc else 0,
        "complete_rate": round(complete_rate, 1),
        "multi_day": multi,
        "seg": seg_data, "cat_read": cat_read, "cat_new": cat_new,
        "top50": top50, "hist": hist, "scatter": scatter,
        "opp": opportunity, "opp_med": opp_med, "opp_top": opp_top,
        "title_f": title_f, "title_m": title_m,
        "tags_cloud": tags_cloud, "momentum": momentum,
        "table": table_rows, "cats": cats,
    }
    return payload


# ---------- HTML 片段 ----------
def _meta_html(p):
    return (f'数据采集日期 <b>{p["date"]}</b> ｜ 榜单 <b>{p["boards"]}</b> 个 ｜ '
            f'书目 <b>{fmt_full(p["total_books"])}</b> 条 ｜ 生成于 {p["generated"]}')


def _kpi_html(p):
    cards = [
        ("总在读", fmt_num(p["total_readers"]), "全榜合计"),
        ("榜单数", f'{p["boards"]}', "男频/女频 × 阅读/新书"),
        ("书目条数", fmt_full(p["total_books"]), "当日快照行"),
        ("平均字数", fmt_num(p["avg_word"]), "每本均值"),
        ("完结率", f'{p["complete_rate"]}%', "阅读榜·由最新章反推"),
    ]
    out = []
    for label, val, sub in cards:
        out.append(f'<div class="kpi"><div class="kpi-v">{val}</div><div class="kpi-l">{label}</div><div class="kpi-s">{sub}</div></div>')
    return "".join(out)


def _opp_list_html(p):
    lines = []
    for o in p["opp_top"]:
        lines.append(
            f'<li><b>{esc(o["cat"])}</b>（{CHANNEL_NAME[o["ch"]]}）— 蓝海指数 '
            f'<b>{fmt_num(o["ratio"])}</b> ｜ 篇均在读 {fmt_num(o["opp"])} ｜ 新书榜 {o["comp"]} 本</li>')
    return '<ol class="rec">' + "".join(lines) + '</ol>'


def _title_note():
    return ('<div class="note">'
            '<b>命名/开篇建议：</b>男频「开局/开始/重生」开篇钩子文化极强，强设定、快节奏起手更易获推；'
            '女频「重生/快穿/穿成/末世」题材主导，穿越/重生类开篇是流量密码。'
            '（题材标签云需本机补采 tags 后启用）</div>')


def _tags_html(p):
    if p["tags_cloud"]:
        tc_items = []
        for cat, tags in list(p["tags_cloud"].items())[:12]:
            chips = " ".join(f'<span class="chip">{esc(t)}</span>' for t, _ in tags)
            tc_items.append(f'<div class="tagrow"><span class="tagcat">{esc(cat)}</span> {chips}</div>')
        return '<div class="tagcloud">' + "".join(tc_items) + '</div>'
    return ('<div class="note">当前环境 tags 为空（题材标签需本机运行 '
            '<code>python src/fetch_tags.py</code> 从详情页补采）。下方以分类(cat_name)作为题材维度。</div>')


def _momentum_html(p):
    m = p["momentum"]
    if not m:
        return ('<div class="note">当前仅 1 日数据（' + p["date"] +
                '）。跨日趋势动量需 ≥2 日快照：本机 cron 每日 15:30 采集后，重新运行本脚本将自动启用'
                '「黑马书榜 / 掉队警示 / 升温最快赛道」对比。</div>')
    horse_items = "".join(
        f'<li>{esc(b["title"])}（{CHANNEL_NAME[b["ch"]]}·{RANK_TYPE_NAME[b["rt"]]}·{esc(b["cat"])}）'
        f' 排名 ↑{b["delta"]}' + (f' ｜ 在读+{fmt_num(b["rddelta"])}' if b["rddelta"] else '') + '</li>'
        for b in m["horses"][:8])
    fall_items = "".join(
        f'<li>{esc(b["title"])}（{CHANNEL_NAME[b["ch"]]}·{RANK_TYPE_NAME[b["rt"]]}·{esc(b["cat"])}）'
        f' 排名 ↓{-b["delta"]}</li>'
        for b in m["falls"][:8])
    cat_items = "".join(
        f'<li>{CHANNEL_NAME[c[0]]}·{RANK_TYPE_NAME[c[1]]}·{esc(c[3])} — 平均排名改善 '
        f'<b>{"↑" if c[4] > 0 else "↓"}{abs(round(c[4], 1))}</b></li>'
        for c in m["cats"][:10])
    return ('<div class="momcols">'
            f'<div><h3>🚀 黑马书榜（排名攀升 Top8）</h3><ol>{horse_items}</ol></div>'
            f'<div><h3>⚠️ 掉队警示（排名下滑 Top8）</h3><ol>{fall_items}</ol></div>'
            f'<div><h3>🔥 升温最快赛道（分类级）</h3><ol>{cat_items}</ol></div>'
            '</div>')


def _trend_note(p):
    if p["multi_day"]:
        return ""
    return ('<div class="note">当前仅 1 日数据（' + p["date"] +
            '）。跨日趋势需 ≥2 日快照；本机 cron 每日 15:30 采集后，重新运行本脚本将自动启用'
            '「排名升降 / 在读增量」对比。</div>')


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
* { box-sizing: border-box; }
body { margin:0; background:#0f1419; color:#e6edf3; font-family:-apple-system,Segoe UI,Microsoft YaHei,sans-serif; }
.wrap { max-width:1080px; margin:0 auto; padding:24px 20px 60px; }
header { border-bottom:1px solid #232c38; padding-bottom:14px; margin-bottom:8px; }
header h1 { font-size:22px; margin:0 0 6px; }
.meta { color:#8b98a5; font-size:13px; }
.kpis { display:flex; flex-wrap:wrap; gap:12px; margin:18px 0 8px; }
.kpi { flex:1; min-width:150px; background:#161d27; border:1px solid #232c38; border-radius:10px; padding:14px 16px; }
.kpi-v { font-size:24px; font-weight:700; color:#e6edf3; }
.kpi-l { font-size:13px; color:#cdd9e5; margin-top:4px; }
.kpi-s { font-size:11px; color:#7d8b99; margin-top:2px; }
section { background:#161d27; border:1px solid #232c38; border-radius:12px; padding:18px 18px 20px; margin:18px 0; }
section h2 { font-size:16px; margin:0 0 4px; }
section .desc { color:#8b98a5; font-size:12px; margin:0 0 12px; line-height:1.6; }
.note { background:#1b2330; border-left:3px solid #6ea8fe; padding:10px 12px; border-radius:6px; color:#aebfcf; font-size:12px; margin-top:12px; line-height:1.6; }
.toggle { display:flex; gap:8px; margin-bottom:8px; }
.toggle button { background:#1f2937; color:#cdd9e5; border:1px solid #2f3a47; border-radius:7px; padding:6px 14px; cursor:pointer; font-size:13px; }
.toggle button.active { background:#2dd4bf; color:#0f1419; border-color:#2dd4bf; font-weight:600; }
.filters { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-bottom:12px; }
.filters select, .filters input { background:#0f1419; color:#e6edf3; border:1px solid #2f3a47; border-radius:7px; padding:7px 10px; font-size:13px; }
.filters .grow { flex:1; min-width:160px; }
table { width:100%; border-collapse:collapse; font-size:13px; }
th,td { text-align:left; padding:7px 8px; border-bottom:1px solid #202833; }
th { color:#8b98a5; font-weight:600; cursor:pointer; position:sticky; top:0; background:#161d27; }
td.num, th.num { text-align:right; font-variant-numeric:tabular-nums; }
.tag { display:inline-block; padding:1px 7px; border-radius:10px; font-size:11px; }
.tag-f { background:rgba(255,126,182,.18); color:#ff7eb6; }
.tag-m { background:rgba(45,212,191,.18); color:#2dd4bf; }
.tag-done { background:rgba(110,168,254,.18); color:#6ea8fe; }
.tag-serial { background:rgba(125,139,153,.18); color:#9fb0c0; }
.tablebox { max-height:520px; overflow:auto; border:1px solid #202833; border-radius:8px; }
footer { color:#6b7785; font-size:12px; margin-top:24px; line-height:1.7; }
.legend { display:flex; gap:16px; font-size:12px; color:#aebfcf; margin:6px 0 0; }
.dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:5px; vertical-align:middle; }
.rec { margin:10px 0 0; padding-left:20px; line-height:1.9; font-size:13px; }
.rec b { color:#2dd4bf; }
.momcols { display:grid; grid-template-columns:1fr 1fr 1fr; gap:16px; }
.momcols h3 { font-size:13px; margin:0 0 6px; color:#cdd9e5; }
.momcols ol { margin:0; padding-left:18px; line-height:1.7; font-size:12px; color:#b9c6d3; }
.chip { display:inline-block; background:rgba(45,212,191,.12); color:#2dd4bf; border:1px solid rgba(45,212,191,.3); border-radius:10px; padding:1px 8px; font-size:11px; margin:2px 3px; }
.tagrow { margin:6px 0; font-size:12px; }
.tagcat { color:#cdd9e5; font-weight:600; margin-right:6px; }
.echart { width:100%; height:360px; }
.echart.tall { height:560px; }
.echart.mid { height:440px; }
</style></head>
<body><div class="wrap">
<header><h1>__TITLE__</h1><div class="meta">__META__</div></header>
<div class="kpis">__KPI__</div>

<section>
  <h2>整体在读分布</h2>
  <p class="desc">四个分段的合计在读（柱高）与书目数（脚注）。男频=青色，女频=粉色；阅读榜实心、新书榜半透明。</p>
  <div id="chart-seg" class="echart"></div>
</section>

<section>
  <h2>分类热度对比</h2>
  <p class="desc">各分类榜单的合计在读（头部集中度）。可在两种榜单类型间切换。</p>
  <div class="toggle">
    <button id="btn-read" class="active" onclick="showCat('read')">阅读榜</button>
    <button id="btn-new" onclick="showCat('new')">新书榜</button>
  </div>
  <div id="cat-read"><div id="chart-catread" class="echart mid"></div></div>
  <div id="cat-new" style="display:none"><div id="chart-catnew" class="echart mid"></div></div>
</section>

<section>
  <h2>全站 Top 50 书榜</h2>
  <p class="desc">按在读排序的全站前 50 本书（颜色区分频道）。</p>
  <div id="chart-top50" class="echart tall"></div>
</section>

<section>
  <h2>字数分布</h2>
  <p class="desc">全部书目的字数分布（对数横轴，因跨度极大）。</p>
  <div id="chart-hist" class="echart"></div>
</section>

<section>
  <h2>字数 vs 在读（头部集中度）</h2>
  <p class="desc">每点为一本书。X=字数（对数），Y=在读（对数）。右上角为「又长又火」的头部作品。</p>
  <div class="legend">
    <span><span class="dot" style="background:#ff7eb6"></span>女频</span>
    <span><span class="dot" style="background:#2dd4bf"></span>男频</span>
  </div>
  <div id="chart-scatter" class="echart mid"></div>
</section>

<section>
  <h2>① 赛道机会矩阵（蓝海识别）</h2>
  <p class="desc">帮作者选赛道：X=竞争度（该分类新书榜书数，越多越卷），Y=机会度（阅读榜篇均在读，需求天花板），气泡大小=该分类总在读。
  虚线为中位数分割线：左上=蓝海（高机会低竞争，优先进入），右上=红海（高机会但竞争激烈）。</p>
  <div id="chart-opp" class="echart mid"></div>
  <h3 style="font-size:14px;margin:14px 0 4px;color:#cdd9e5;">📌 推荐赛道 Top10（蓝海指数 = 篇均在读 ÷ 新书榜书数，越高越值得进）</h3>
  __OPP_LIST__
</section>

<section>
  <h2>② 标题 / 开篇范式</h2>
  <p class="desc">按性别统计标题高频二字片段，揭示平台流量偏好的命名与开篇风格。</p>
  <div id="chart-titlef" class="echart mid"></div>
  <div id="chart-titlem" class="echart mid"></div>
  __TITLE_NOTE__
  <h3 style="font-size:14px;margin:14px 0 4px;color:#cdd9e5;">题材标签云（按分类）</h3>
  __TAGS_HTML__
</section>

<section>
  <h2>③ 跨日趋势动量（核心「趋势」）</h2>
  <p class="desc">对齐连续两日的同一本书，识别正在升温 / 掉队的题材与作品。需 ≥2 日数据。</p>
  __MOM_HTML__
</section>

<section>
  <h2>交互式榜单浏览器</h2>
  <p class="desc">按频道 / 榜单类型 / 分类筛选，支持书名或作者搜索，点击表头排序。</p>
  <div class="filters">
    <select id="f-ch"><option value="-1">全部频道</option><option value="0">女频</option><option value="1">男频</option></select>
    <select id="f-rt"><option value="-1">全部榜单</option><option value="1">新书榜</option><option value="2">阅读榜</option></select>
    <select id="f-cat"><option value="-1|-1|-1">全部分类</option>__CATS_OPTS__</select>
    <input id="f-q" class="grow" placeholder="搜索书名 / 作者…">
  </div>
  <div class="tablebox">
    <table id="tbl"><thead><tr>
      <th data-k="0" class="num">排名</th><th data-k="2">书名</th><th data-k="3">作者</th>
      <th data-k="6">频道</th><th data-k="7">榜单</th><th data-k="9">分类</th>
      <th data-k="4" class="num">在读</th><th data-k="5" class="num">字数</th><th data-k="10">状态</th>
    </tr></thead><tbody></tbody></table>
  </div>
</section>

<section>
  <h2>跨日趋势（K线式对比）</h2>
  __TREND_NOTE__
</section>

<footer>
  数据来源：番茄小说榜单内部 API + 明文详情接口（绕过字体反爬）。本看板由 <code>src/report.py</code> 从 SQLite 生成，
  图表采用 Apache ECharts（内联），零外部网络依赖、可离线打开。<br>
  作者向指标说明：赛道机会矩阵=新书榜书数(竞争) × 阅读榜篇均在读(机会)；标题范式来自标题 n-gram；完结率由 latest_chapter 反推；
  跨日动量需 ≥2 日快照（本机 cron 每日 15:30 累积）。tags 题材标签需本机运行 <code>python src/fetch_tags.py</code> 补采。
</footer>
</div>

<script>__ECHARTS_JS__</script>
<script>
const DATA = __DATA__;
const CH = {0:"女频",1:"男频"}, RT={1:"新书榜",2:"阅读榜"};
const COL = {0:"#ff7eb6",1:"#2dd4bf"};
function fmt(n){ if(n==null) return "-"; n=+n; if(n>=1e8) return (n/1e8).toFixed(2)+"亿"; if(n>=1e4) return (n/1e4).toFixed(1)+"万"; return ""+Math.round(n); }
function esc(s){ return String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c])); }

const AXIS = {
  axisLine:{lineStyle:{color:"#3a4654"}},
  axisLabel:{color:"#8b98a5"},
  splitLine:{lineStyle:{color:"#202833"}},
  nameTextStyle:{color:"#8b98a5"}
};
const ALLC = [];
function mk(id){ const c=echarts.init(document.getElementById(id)); ALLC.push(c); return c; }

// ---- 整体在读分布（4 段竖向柱） ----
(function(){
  const d=DATA.seg;
  mk("chart-seg").setOption({
    textStyle:{color:"#cdd9e5"},
    grid:{left:"3%",right:"5%",top:24,bottom:48,containLabel:true},
    tooltip:{trigger:"axis",axisPointer:{type:"shadow"},valueFormatter:v=>fmt(v)},
    xAxis:Object.assign({type:"category",data:d.map(x=>x.label)},AXIS),
    yAxis:Object.assign({type:"value",name:"总在读"},AXIS),
    series:[{type:"bar",data:d.map(x=>({value:x.value,itemStyle:{color:x.color,borderRadius:[4,4,0,0]}})),
      label:{show:true,position:"top",color:"#e6edf3",fontSize:11,formatter:p=>fmt(p.value)}}]
  });
})();

// ---- 分类热度（横向柱，可切换） ----
function hbar(id, items){
  const n=items.map(x=>x.name), v=items.map(x=>x.value), c=items.map(x=>COL[x.ch]);
  n.reverse(); v.reverse(); c.reverse();
  mk(id).setOption({
    textStyle:{color:"#cdd9e5"},
    grid:{left:"3%",right:"12%",top:16,bottom:24,containLabel:true},
    tooltip:{trigger:"axis",axisPointer:{type:"shadow"},valueFormatter:val=>fmt(val)},
    xAxis:Object.assign({type:"value"},AXIS),
    yAxis:Object.assign({type:"category",data:n,axisLabel:{color:"#8b98a5",fontSize:11}},AXIS),
    series:[{type:"bar",data:v.map((val,i)=>({value:val,itemStyle:{color:c[i],borderRadius:[0,4,4,0]}})),
      label:{show:true,position:"right",color:"#cdd9e5",fontSize:10,formatter:p=>fmt(p.value)}}]
  });
}
hbar("chart-catread", DATA.cat_read);
hbar("chart-catnew", DATA.cat_new);
function showCat(which){
  document.getElementById("cat-read").style.display = which==="read"?"block":"none";
  document.getElementById("cat-new").style.display = which==="new"?"block":"none";
  document.getElementById("btn-read").classList.toggle("active", which==="read");
  document.getElementById("btn-new").classList.toggle("active", which==="new");
  setTimeout(()=>ALLC.forEach(c=>c.resize()),0);
}

// ---- Top50 横向柱 ----
(function(){
  const d=DATA.top50.slice().reverse();
  mk("chart-top50").setOption({
    textStyle:{color:"#cdd9e5"},
    grid:{left:"3%",right:"12%",top:10,bottom:24,containLabel:true},
    tooltip:{trigger:"axis",axisPointer:{type:"shadow"},valueFormatter:v=>fmt(v),
      formatter:p=>{const i=p[0].dataIndex; return d[i].name+"<br/>"+esc(d[i].extra)+"<br/>在读 "+fmt(d[i].value);}},
    xAxis:Object.assign({type:"value"},AXIS),
    yAxis:Object.assign({type:"category",data:d.map(x=>x.name),axisLabel:{color:"#8b98a5",fontSize:11}},AXIS),
    series:[{type:"bar",data:d.map(x=>({value:x.value,itemStyle:{color:x.color,borderRadius:[0,4,4,0]}})),
      label:{show:true,position:"right",color:"#cdd9e5",fontSize:9,formatter:p=>fmt(p.value)}}]
  });
})();

// ---- 字数分布直方图 ----
(function(){
  const h=DATA.hist; if(!h.edges.length) return;
  const labels=h.edges.slice(0,-1).map(e=>fmt(e));
  mk("chart-hist").setOption({
    textStyle:{color:"#cdd9e5"},
    grid:{left:"3%",right:"4%",top:20,bottom:46,containLabel:true},
    tooltip:{trigger:"axis",axisPointer:{type:"shadow"}},
    xAxis:Object.assign({type:"category",data:labels,name:"字数（对数轴）",axisLabel:{color:"#8b98a5",rotate:35,fontSize:9,interval:2}},AXIS),
    yAxis:Object.assign({type:"value",name:"书数"},AXIS),
    series:[{type:"bar",data:h.counts,itemStyle:{color:"#6ea8fe",borderRadius:[3,3,0,0]}}]
  });
})();

// ---- 字数 vs 在读 散点（双对数） ----
(function(){
  const f=[], m=[];
  for(const p of DATA.scatter){ (p[2]===0?f:m).push([p[0],p[1]]); }
  mk("chart-scatter").setOption({
    textStyle:{color:"#cdd9e5"},
    legend:{data:["女频","男频"],textStyle:{color:"#8b98a5"},top:0},
    grid:{left:"3%",right:"5%",top:36,bottom:42,containLabel:true},
    tooltip:{trigger:"item",formatter:p=>CH[p.seriesIndex===0?0:1]+"<br/>字数 "+fmt(p.value[0])+"<br/>在读 "+fmt(p.value[1])},
    xAxis:Object.assign({type:"log",name:"字数"},AXIS),
    yAxis:Object.assign({type:"log",name:"在读"},AXIS),
    series:[
      {name:"女频",type:"scatter",data:f,symbolSize:3,itemStyle:{color:"rgba(255,126,182,.5)"}},
      {name:"男频",type:"scatter",data:m,symbolSize:3,itemStyle:{color:"rgba(45,212,191,.5)"}}
    ]
  });
})();

// ---- 赛道机会矩阵（气泡） ----
(function(){
  const med=DATA.opp_med;
  const f=[], m=[];
  for(const o of DATA.opp){ (o.ch===0?f:m).push({value:[o.comp,o.opp,o.size], name:o.cat}); }
  mk("chart-opp").setOption({
    textStyle:{color:"#cdd9e5"},
    legend:{data:["女频","男频"],textStyle:{color:"#8b98a5"},top:0},
    grid:{left:"3%",right:"5%",top:36,bottom:46,containLabel:true},
    tooltip:{trigger:"item",formatter:p=>p.name+"<br/>竞争度(新书榜) "+p.value[0]+" 本<br/>机会度(篇均在读) "+fmt(p.value[1])},
    xAxis:Object.assign({type:"value",name:"竞争度（新书榜书数）"},AXIS),
    yAxis:Object.assign({type:"value",name:"机会度（阅读榜篇均在读）"},AXIS),
    series:[
      {name:"女频",type:"scatter",data:f,symbolSize:d=>d[2],itemStyle:{color:"rgba(255,126,182,.55)"},
        markLine:{silent:true,symbol:"none",lineStyle:{color:"#5a6b7a",type:"dashed"},
          data:[{xAxis:med[0]},{yAxis:med[1]}]}},
      {name:"男频",type:"scatter",data:m,symbolSize:d=>d[2],itemStyle:{color:"rgba(45,212,191,.55)"}}
    ]
  });
})();

// ---- 推荐赛道 Top10（横向柱，动态插入到机会矩阵 section 末尾） ----
(function(){
  const sec=document.querySelectorAll("section")[5];
  const div=document.createElement("div");
  div.className="echart"; div.style.marginTop="14px";
  sec.appendChild(div);
  const d=DATA.opp_top.slice().reverse();
  const c=echarts.init(div);
  ALLC.push(c);
  c.setOption({
    textStyle:{color:"#cdd9e5"},
    grid:{left:"3%",right:"10%",top:10,bottom:24,containLabel:true},
    tooltip:{trigger:"axis",axisPointer:{type:"shadow"},
      formatter:p=>{const i=p[0].dataIndex; const o=d[i]; return o.cat+"（"+CH[o.ch]+"）<br/>蓝海指数 "+fmt(o.ratio)+"<br/>篇均在读 "+fmt(o.opp)+"<br/>新书榜 "+o.comp+" 本";}},
    xAxis:Object.assign({type:"value",name:"蓝海指数"},AXIS),
    yAxis:Object.assign({type:"category",data:d.map(x=>x.cat),axisLabel:{color:"#8b98a5",fontSize:11}},AXIS),
    series:[{type:"bar",data:d.map(x=>({value:x.ratio,itemStyle:{color:COL[x.ch],borderRadius:[0,4,4,0]}})),
      label:{show:true,position:"right",color:"#cdd9e5",fontSize:10,formatter:p=>fmt(p.value)}}]
  });
})();

// ---- 标题范式（横向柱） ----
function titleBar(id, items, color){
  const d=items.slice().reverse();
  mk(id).setOption({
    textStyle:{color:"#cdd9e5"},
    grid:{left:"3%",right:"9%",top:10,bottom:24,containLabel:true},
    tooltip:{trigger:"axis",axisPointer:{type:"shadow"}},
    xAxis:Object.assign({type:"value"},AXIS),
    yAxis:Object.assign({type:"category",data:d.map(x=>x.name),axisLabel:{color:"#8b98a5",fontSize:11}},AXIS),
    series:[{type:"bar",data:d.map(x=>({value:x.value,itemStyle:{color:color,borderRadius:[0,4,4,0]}})),
      label:{show:true,position:"right",color:"#cdd9e5",fontSize:10}}]
  });
}
titleBar("chart-titlef", DATA.title_f, "#ff7eb6");
titleBar("chart-titlem", DATA.title_m, "#2dd4bf");

// ---- 表格 ----
const tbl = document.getElementById("tbl").getElementsByTagName("tbody")[0];
let sortKey=4, sortDir=-1;
function render(){
  const fch=+document.getElementById("f-ch").value;
  const frt=+document.getElementById("f-rt").value;
  const fcat=document.getElementById("f-cat").value;
  const [cc,cr,cid]=fcat.split("|").map(Number);
  const q=document.getElementById("f-q").value.trim().toLowerCase();
  let rows=DATA.table.filter(r=>{
    if(fch>=0 && r[6]!==fch) return false;
    if(frt>=0 && r[7]!==frt) return false;
    if(cc>=0 && !(r[6]===cc && r[7]===cr && r[8]===String(cid))) return false;
    if(q && !(r[2].toLowerCase().includes(q) || r[3].toLowerCase().includes(q))) return false;
    return true;
  });
  rows.sort((a,b)=> (a[sortKey]>b[sortKey]?1:a[sortKey]<b[sortKey]?-1:0)*sortDir);
  rows=rows.slice(0,500);
  let h="";
  for(const r of rows){
    const chCls = r[6]===0?"tag-f":"tag-m";
    const done = r[10]===1;
    const stCls = done?"tag-done":"tag-serial";
    const stTxt = done?"完结":"连载";
    h+=`<tr><td class="num">${r[0]}</td><td>${esc(r[2])}</td><td>${esc(r[3])}</td>`+
       `<td><span class="tag ${chCls}">${CH[r[6]]}</span></td><td>${RT[r[7]]}</td><td>${esc(r[9])}</td>`+
       `<td class="num">${fmt(r[4])}</td><td class="num">${fmt(r[5])}</td>`+
       `<td><span class="tag ${stCls}">${stTxt}</span></td></tr>`;
  }
  tbl.innerHTML=h;
}
document.getElementById("f-ch").onchange=render;
document.getElementById("f-rt").onchange=render;
document.getElementById("f-cat").onchange=render;
document.getElementById("f-q").oninput=render;
document.querySelectorAll("#tbl th").forEach(th=>{
  th.onclick=()=>{ const k=+th.dataset.k; if(k===sortKey) sortDir*=-1; else { sortKey=k; sortDir = (k===0||k===4||k===5)?-1:1; } render(); };
});
render();

window.addEventListener("resize", ()=>ALLC.forEach(c=>c.resize()));
</script>
</body></html>"""


def render_html(p):
    cats_opts = "".join(
        f'<option value="{ch}|{rt}|{cid}">{CHANNEL_NAME[ch]}·{RANK_TYPE_NAME[rt]}·{esc(cn)}</option>'
        for ch, rt, cid, cn in p["cats"])

    echarts_js = ""
    if os.path.exists(ECHARTS_SRC):
        with open(ECHARTS_SRC, "r", encoding="utf-8") as f:
            echarts_js = f.read()

    data_json = json.dumps({
        "date": p["date"], "seg": p["seg"], "cat_read": p["cat_read"], "cat_new": p["cat_new"],
        "top50": p["top50"], "hist": p["hist"], "scatter": p["scatter"],
        "opp": p["opp"], "opp_med": p["opp_med"], "opp_top": p["opp_top"],
        "title_f": p["title_f"], "title_m": p["title_m"],
        "table": p["table"], "cats": [[ch, rt, cid, cn] for ch, rt, cid, cn in p["cats"]],
    }, ensure_ascii=False)

    return TEMPLATE.replace("__TITLE__", f"番茄小说榜单 · 作者决策看板 · {p['date']}") \
        .replace("__META__", _meta_html(p)) \
        .replace("__KPI__", _kpi_html(p)) \
        .replace("__OPP_LIST__", _opp_list_html(p)) \
        .replace("__TITLE_NOTE__", _title_note()) \
        .replace("__TAGS_HTML__", _tags_html(p)) \
        .replace("__MOM_HTML__", _momentum_html(p)) \
        .replace("__TREND_NOTE__", _trend_note(p)) \
        .replace("__CATS_OPTS__", cats_opts) \
        .replace("__ECHARTS_JS__", echarts_js) \
        .replace("__DATA__", data_json)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.path.join(ROOT, "fanqie_rank.db"))
    ap.add_argument("--date", default=None, help="指定日期 YYYY-MM-DD（默认最新）")
    ap.add_argument("--out", default=os.path.join(ROOT, "reports"))
    args = ap.parse_args()
    dates, sel, rows, con = load(args.db, args.date)
    try:
        p = build_payload(dates, sel, rows, con)
    finally:
        con.close()
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{sel}_dashboard.html")
    html_text = render_html(p)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_text)
    print(f"[+] 看板已生成: {out_path}")
    print(f"    日期={sel} 榜单={p['boards']} 书目={p['total_books']} 总在读={fmt_num(p['total_readers'])} "
          f"完结率={p['complete_rate']}% 多日={p['multi_day']} 机会维度={len(p['opp'])} "
          f"echarts内联={'是' if os.path.exists(ECHARTS_SRC) else '否(缺失!)'}")


if __name__ == "__main__":
    main()
