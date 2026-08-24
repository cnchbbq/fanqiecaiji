"""历史回填：把 rank_daily 已有日期的书名词频物化进 titles_daily（幂等，可重复跑）。

配合 C 层改造：Web 端 getTitles 改为读 titles_daily 表；未物化的日期会走 jieba 实时兜底，
回填完成后热路径即为零 jieba。

用法：
  python src/backfill_titles.py                # 回填全部历史日期
  python src/backfill_titles.py 2026-08-17     # 只回填某一天
  python src/backfill_titles.py --since 2026-08-10 --until 2026-08-20
"""

import os
import sys
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import store  # noqa: E402
import titles_freq_bridge  # noqa: E402

DB_PATH = os.path.join(ROOT, "fanqie_rank.db")


def list_dates(con, since=None, until=None):
    sql = "SELECT DISTINCT crawl_date FROM rank_daily"
    params = []
    conds = []
    if since:
        conds.append("crawl_date>=?")
        params.append(since)
    if until:
        conds.append("crawl_date<=?")
        params.append(until)
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY crawl_date"
    return [r[0] for r in con.execute(sql, params).fetchall()]


def main():
    ap = argparse.ArgumentParser(description="回填 titles_daily 词频物化数据")
    ap.add_argument("dates", nargs="*", help="指定日期（YYYY-MM-DD，可多个）；缺省=全部历史日期")
    ap.add_argument("--since", default=None, help="起始日期（含）")
    ap.add_argument("--until", default=None, help="结束日期（含）")
    ap.add_argument("--db", default=DB_PATH, help="数据库路径")
    args = ap.parse_args()

    con = store.init_db(args.db)
    if args.dates:
        dates = args.dates
    else:
        dates = list_dates(con, args.since, args.until)

    print(f"[*] 待回填 {len(dates)} 个日期: {dates}")
    ok = fail = 0
    for d in dates:
        try:
            n = titles_freq_bridge.compute_titles_daily(con, d)
            con.commit()
            print(f"[+] {d} 词频物化 {n} 条")
            ok += 1
        except Exception as e:  # noqa: BLE001
            print(f"[!] {d} 失败: {e}")
            fail += 1
    con.close()
    print(f"[*] 完成：成功 {ok} / 失败 {fail}")


if __name__ == "__main__":
    main()
