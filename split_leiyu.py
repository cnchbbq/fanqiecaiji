import os
import re

src = r"E:\projeck\my_project\0812_fanqienovel_caiji\data\raw\books\《雷雨》\雷雨.txt"
out_dir = r"E:\projeck\my_project\0812_fanqienovel_caiji\data\raw\books\《雷雨》\分章"
os.makedirs(out_dir, exist_ok=True)

with open(src, encoding="utf-8") as f:
    lines = f.readlines()

# 章节起始锚点：每个锚点标记一个章节正文起始行（去除首尾空白后整行相等）
# 第一个章节（书名页+作者序）从文件开头起，其余按锚点切分
markers = ["雷　雨", "序　幕", "第一幕", "第二幕", "第三幕", "第四幕", "尾　声"]
titles = [
    "01_书名页与作者序",
    "02_人物表与场景",
    "03_序幕",
    "04_第一幕",
    "05_第二幕",
    "06_第三幕",
    "07_第四幕",
    "08_尾声",
]

marker_pos = []
for marker in markers:
    found = None
    for i, ln in enumerate(lines):
        if ln.strip() == marker:
            found = i
            break
    if found is None:
        raise SystemExit(f"未找到锚点: {marker!r}")
    marker_pos.append(found)

starts = [0] + marker_pos          # 第一章从文件开头（标题页）起
starts.append(len(lines))          # 末尾哨兵

report = []
for k in range(len(titles)):
    title = titles[k]
    start = starts[k]
    end = starts[k + 1]
    chunk = lines[start:end]
    out_path = os.path.join(out_dir, title + ".txt")
    with open(out_path, "w", encoding="utf-8") as w:
        w.writelines(chunk)
    report.append((title, start + 1, end, len(chunk)))

print(f"源文件总行数: {len(lines)}")
print(f"输出目录: {out_dir}\n")
for title, s, e, n in report:
    print(f"{title}.txt  行 {s}-{e}  共 {n} 行")
