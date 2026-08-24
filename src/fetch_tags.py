"""本机补采题材标签（tags）。

为什么独立成脚本：每日 15:30 的采集任务（src/pipeline.py）只调用可靠的
/api/book/info 明文接口拿 书名/作者/状态/字数/在读，**不抓 tags**——
因为 tags 只存在于 SSR 详情页 /page/<id>，而该页面在沙箱环境会被 WAF 限流。
把 tags 抓取塞进每日任务会拖慢、拖垮稳健的日常采集。

因此 tags 作为「一次性 / 按需」的本地 backfill 单独提供：
  - 在本机（非沙箱、/page 接口可达）运行本脚本即可补回每个书的题材标签；
  - 支持 --resume（跳过已打标签的书），可多次续跑；
  - 只有真正解析到标签才写库，抓取失败的书保持原状、不影响后续补采。

运行:  python src/fetch_tags.py [--limit 200] [--delay 0.8] [--resume] [--force]
"""

import argparse
import json
import os
import sys
import time
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import http_client  # noqa: E402
import fetch_detail  # noqa: E402
import store  # noqa: E402

DB_PATH = os.path.join(ROOT, "fanqie_rank.db")
PAGE_URL = "https://fanqienovel.com/page/{book_id}"


def is_tagged(con, book_id):
    row = con.execute("SELECT tags FROM books WHERE book_id=?", (book_id,)).fetchone()
    if not row:
        return False
    try:
        return bool(json.loads(row[0] or "[]"))
    except Exception:
        return False


def backfill(limit=0, delay=0.8, resume=False, force=False):
    con = store.init_db(DB_PATH)
    # 取所有 book_id（来自 books 主表，每本书一行）
    book_ids = [r[0] for r in con.execute("SELECT book_id FROM books").fetchall()]
    if resume and not force:
        book_ids = [b for b in book_ids if not is_tagged(con, b)]
    if force:
        # force 仍只重跑当前未成功打标的，避免无谓请求
        book_ids = [b for b in book_ids if not is_tagged(con, b)]
    if limit:
        book_ids = book_ids[:limit]

    print(f"[*] 待补采标签的书: {len(book_ids)} 本")
    ok = 0
    fail = 0
    tagged = 0
    for i, bid in enumerate(book_ids, 1):
        url = PAGE_URL.format(book_id=bid)
        tags = []
        try:
            html = http_client.fetch_html(url, timeout=25, retries=2, delay=0.5)
            info = fetch_detail.parse_detail(html)
            tags = info.get("tags") or []
        except Exception as e:  # noqa: BLE001
            fail += 1
            if i % 50 == 0:
                print(f"  [{i}/{len(book_ids)}] 失败累计={fail} 成功={ok}")
            time.sleep(delay)
            continue
        if tags:
            # 写 books + rank_daily（所有日期）
            con.execute("UPDATE books SET tags=? WHERE book_id=?",
                        (json.dumps(tags, ensure_ascii=False), bid))
            con.execute("UPDATE rank_daily SET tags=? WHERE book_id=?",
                        (json.dumps(tags, ensure_ascii=False), bid))
            con.commit()
            tagged += 1
        ok += 1
        if i % 50 == 0:
            print(f"  [{i}/{len(book_ids)}] 已打标={tagged} 成功响应={ok} 失败={fail}")
        time.sleep(delay)

    con.close()
    print(f"[+] 完成: 成功响应={ok} 实际打标={tagged} 失败={fail}")
    print("    重新运行 `python src/report.py` 即可在「标题/开篇范式」模块看到题材标签云。")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="最多补采 N 本（0=全部未打标的）")
    ap.add_argument("--delay", type=float, default=0.8)
    ap.add_argument("--resume", action="store_true", help="只处理尚未打标的书（默认即如此）")
    ap.add_argument("--force", action="store_true", help="忽略已打标，重新抓取未成功打标的")
    args = ap.parse_args()
    backfill(limit=args.limit, delay=args.delay, resume=args.resume, force=args.force)
