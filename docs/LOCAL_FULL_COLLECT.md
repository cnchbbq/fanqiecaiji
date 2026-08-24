# 本机 FULL 补采 SOP（题材标签 tags）

## 背景
每日 15:30 的采集任务（`src/pipeline.py`，含 WorkBuddy 自动化与 `install_task.bat`）只调用
可靠的明文接口 `/api/book/info` 抓取 **书名 / 作者 / 完结状态 / 字数 / 在读**。
**题材标签 `tags` 不在该接口返回**，只存在于 SSR 详情页 `/page/<book_id>`。
该页面在沙箱环境会被 WAF 限流，因此未并入每日任务，以免拖慢稳健的日常采集。

需要题材标签（用于看板「标题/开篇范式」模块下的题材标签云）时，在本机**单独运行**补采脚本即可。

## 前置
- 本机可访问 `fanqienovel.com/page/<book_id>`（非沙箱 WAF 环境）。
- 使用隔离解释器：
  `C:/Users/EDY/.workbuddy/binaries/python/envs/fanqie/Scripts/python.exe`
- 项目根目录：`E:/projeck/my_project/0812_fanqienovel_caiji`

## 步骤
```bash
cd E:/projeck/my_project/0812_fanqienovel_caiji

# 全量补采（自动跳过已打标的书，可多次续跑）
python src/fetch_tags.py --delay 0.8

# 先小批量试跑 200 本验证接口可达
python src/fetch_tags.py --limit 200 --delay 0.8

# 强制重抓（仍只重抓未成功打标的）
python src/fetch_tags.py --force
```
- 脚本只把**真正解析到标签**的书写入 DB；抓取失败的书保持原状，不影响后续补采。
- 进度每 50 本打印一次；可随时 Ctrl+C 中断，下次加 `--resume`（默认即跳过已打标）续跑。

## 刷新看板
```bash
python src/report.py
```
重新打开 `reports/<日期>_dashboard.html`：
- 「② 标题/开篇范式」模块下方出现**题材标签云**（按分类聚合 Top8 标签）。

## 数据完整性说明
| 字段 | 来源 | 是否每日自动 |
|---|---|---|
| 书名 / 作者 | `/api/book/info` | ✅ 每日 |
| 在读 / 字数 | 榜单 API + book/info | ✅ 每日 |
| 完结状态 | `latest_chapter` 反推（`store.derive_is_complete`） | ✅ 每日 |
| 题材标签 tags | `/page/<id>`（SSR） | ⚠️ 需本机 `fetch_tags.py` 补采 |

> 若日后希望每日自动带标签，可在本机 `run_daily.bat` 末尾追加一行
> `python src/fetch_tags.py --resume`，但会增加约 7400 次 `/page` 请求、且依赖该接口不被限流。
