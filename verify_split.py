import os, hashlib

base = r"E:\projeck\my_project\0812_fanqienovel_caiji\data\raw\books\《雷雨》"
src = os.path.join(base, "雷雨.txt")
split_dir = os.path.join(base, "分章")

files = [
    "01_书名页与作者序.txt",
    "02_人物表与场景.txt",
    "03_序幕.txt",
    "04_第一幕.txt",
    "05_第二幕.txt",
    "06_第三幕.txt",
    "07_第四幕.txt",
    "08_尾声.txt",
]

with open(src, encoding="utf-8") as f:
    orig = f.read().split("\n")
# 去掉可能因末尾换行产生的空尾元素
if orig and orig[-1] == "":
    orig = orig[:-1]

chunks = []
for fn in files:
    with open(os.path.join(split_dir, fn), encoding="utf-8") as f:
        c = f.read().split("\n")
    if c and c[-1] == "":
        c = c[:-1]
    chunks.append((fn, c))

# 1) 行数核对
total_split = sum(len(c) for _, c in chunks)
print(f"原文件行数: {len(orig)}")
print(f"拆分合计行数: {total_split}")
print(f"行数是否一致: {len(orig) == total_split}")

# 2) 拼接后逐行比对
joined = []
for _, c in chunks:
    joined.extend(c)
print(f"拼接后逐行完全一致: {joined == orig}")

# 3) 找出首个不一致行
diffs = []
for i, (a, b) in enumerate(zip(orig, joined)):
    if a != b:
        diffs.append((i + 1, a, b))
        if len(diffs) <= 5:
            pass
if diffs:
    print(f"\n发现 {len(diffs)} 处不一致，前 5 处（行号/原文/拼接）:")
    for ln, a, b in diffs[:5]:
        print(f"  L{ln}: ORIG={a!r}\n       JOIN={b!r}")
else:
    print("无逐行差异。")

# 4) 文件边界截断检查（每文件首行应为章节标题或标题页起始）
print("\n各文件首行：")
for fn, c in chunks:
    print(f"  {fn}: {c[0]!r}")

# 5) 重复行检查（跨文件整体）
from collections import Counter
all_lines = [(fn, idx, line) for fn, c in chunks for idx, line in enumerate(c)]
nonblank = [line for _, _, line in all_lines if line.strip()]
dups = {ln: n for ln, n in Counter(nonblank).items() if n > 1}
# 仅列出非章节标题的重复（标题重复是预期的，如"开幕时…"等场景说明）
print(f"\n非空行中重复内容数（含章节标题等）：{len(dups)}")
for ln, n in list(dups.items())[:10]:
    print(f"  重复 {n} 次: {ln!r}")

# 6) 相邻文件衔接处检查（上文件末行 + 下文件首行）
print("\n衔接处（上一文件末 3 行 → 下一文件首行）:")
for k in range(len(chunks) - 1):
    prev_fn, prev = chunks[k]
    next_fn, nxt = chunks[k + 1]
    tail = [l for l in prev[-3:] if l.strip()]
    print(f"  [{prev_fn}] ...{tail[-1][:40] if tail else ''!r}")
    print(f"  →  [{next_fn}] 首: {nxt[0]!r}")
