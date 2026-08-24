# 番茄小说榜单情报台 · 网站版（Phase 6）

面向网文作者的番茄小说平台趋势与赛道机会分析网站。
Next.js 15（App Router） + React 19 + Tailwind v3 + ECharts + Turso(libSQL) + TypeScript；
标题高频词基于 `@node-rs/jieba` 真分词 + 网文领域词表。

## 目录
```
web/
  app/
    page.tsx              首页看板（KPI·含环比涨跌+快照日历 / ①机会矩阵·频道Tab / 蓝海榜·男女频分栏 / ②标题范式 / ③趋势动量·双榜切换 / 榜单浏览器；支持 ?date= 回看历史快照）
    search/page.tsx       书籍搜索页
    book/[id]/page.tsx    单书详情页（排名轨迹 + 所在榜单）
    subscriptions/page.tsx 赛道/单书订阅管理
    admin/page.tsx        管控后台（登录/状态/日志/触发采集）
    api/
      kpi/route.ts        整体指标
      opportunity/route.ts  赛道机会矩阵
      titles/route.ts     标题高频词（jieba 分词真词）
      trend/route.ts      跨日趋势动量
      books/route.ts      书籍搜索/筛选/分页
      book/[id]/route.ts  单书详情 + 排名轨迹 JSON
      subscribe/route.ts  订阅增/删/列（GET/POST/DELETE）
      admin/login|logout|status|collect  管控后台接口（需鉴权）
      cron/refresh         由 Vercel Cron 每日调用，刷新 ISR 缓存
      cron/notify          每日计算订阅变化并推送 Webhook
    robots.ts / sitemap.ts  合规与 SEO
  lib/
    db.ts                 @libsql 连接（Turso 优先，本地 SQLite 兜底）+ 订阅表 schema
    queries.ts            聚合查询（含单书详情/订阅/变化计算；classifyQuadrant 统一四象限口径）
    titles.ts             标题高频词：jieba 真分词 + 网文领域词表（user dict）
    auth.ts               管控后台签名 Cookie 鉴权（HMAC-SHA256，12h 会话）
    format.ts             数值格式化（亿/万）
  components/
    OpportunityChart.tsx  赛道气泡矩阵（四象限底色与读图指南严格一致；全部/女频/男频 Tab，单频道中位线重算）
    HBar.tsx              横向条形图
    BooksTable.tsx        交互式榜单浏览器（书名链详情页；支持 selectedDate 历史快照）
    BookTrendChart.tsx    单书排名轨迹折线（双轴）
    TrendMomentum.tsx     跨日趋势动量（新书榜/阅读榜可切换；升温赛道→同分类对标黑马书下钻）
    DateBar.tsx           快照日历（月历弹层，仅高亮有快照的日期；合并于 KPI 数据日期卡片）
    SearchBox.tsx         首页搜索框（回车/按钮跳 /search?q=）
  middleware.ts           轻量 API 限流（120 次/分钟/IP）
  scripts/
    sync_to_turso.py      本地库 → Turso 同步（含订阅表，幂等 upsert）
    setup_turso.sql       手动建表 SQL
  vercel.json             Vercel 配置 + 每日 15:30/15:45 Cron
  .env.example            环境变量模板
（项目根）.github/workflows/sync-to-turso.yml  push main 且 fanqie_rank.db 变更时自动同步 Turso
```

## 本地运行（用现有本地 SQLite）
```bash
cd web
npm install
npm run dev        # http://localhost:3000
```
默认读取项目根目录 `fanqie_rank.db`（`lib/db.ts` 兜底 `file:../fanqie_rank.db`）。

本地体验 `/admin`：在 `.env.local` 设 `ADMIN_PASSWORD=xxx` 与 `ALLOW_COLLECT_ON_SERVER=1`，
即可在网页触发采集（需同机有 Python 与 `src/pipeline.py`）。

## 部署到 Vercel + Turso（公网，面向作者）
1. **建 Turso 数据库**：https://turso.tech → 新建 db，拿到 `libsql://xxx.turso.io` 与 auth token。
2. **首次同步数据**：
   ```bash
   pip install libsql-client
   TURSO_URL=libsql://xxx.turso.io TURSO_AUTH_TOKEN=xxx \
       python scripts/sync_to_turso.py
   ```
3. **Vercel 环境变量**：见 `.env.example`（DATABASE_URL / TURSO_AUTH_TOKEN / ADMIN_PASSWORD / ADMIN_SECRET / NEXT_PUBLIC_SITE_URL）。
4. **导入仓库到 Vercel**，Framework 选 Next.js，根目录 `web`，自动识别。
5. **每日采集**：`vercel.json` 已配置 `crons` 在 15:30 调用 `/api/cron/refresh`（仅刷新缓存）。
   实际采集仍在**你的主机**完成（WorkBuddy 自动化 / 任务计划每日 15:30 跑 `src/pipeline.py`），
   跑完追加一步 `python scripts/sync_to_turso.py` 即可把快照推到云端；
   或由 GitHub Actions 自动同步（见下「CI 自动同步」）。
   - 自托管（Docker/VPS）可在 `.env` 设 `ALLOW_COLLECT_ON_SERVER=1`，由 `/admin` 网页直接触发采集。

## CI 自动同步（GitHub Actions）
- 项目根 `.github/workflows/sync-to-turso.yml`：push 到 `main` 且 `fanqie_rank.db` 有变更时，
  自动 `pip install libsql-client && python scripts/sync_to_turso.py` 推送最新快照。
- 需在仓库 Secrets 配置 `TURSO_URL` 与 `TURSO_AUTH_TOKEN`。

## 管控后台 `/admin`
- 密码登录（Cookie 签名会话，12h 有效）。
- 查看最新快照日期、当日书目数、累计日期、采集日志（`logs/daily.log` 末尾）。
- 在自托管环境可一键触发采集 + 刷新看板。
- 路由 `robots.txt` 已 `disallow: /admin, /api/admin, /api/cron`。

## 单书详情页 `/book/[book_id]`
- 信息卡（书名/作者/完结状态）+ **排名轨迹时间线**（ECharts 双轴：最好排名反转 Y 轴 + 在读）。
- 展示该书最新一日所在的所有榜单（频道·榜单类型·分类）及排名/在读/字数。
- 榜单浏览器与搜索页的书名均链至此页。

## 订阅与变化提醒 `/subscriptions`
- 关注某赛道（`cat_name`）或某本书（`book_id`）；数据存 `subscriptions` 表（本地/Turso 通用）。
- 每日 15:45 Vercel Cron 调 `/api/cron/notify`：计算各订阅相对上一日的
  在读增量、排名上升书数、代表书波动，组装 JSON 报告。
- 配置了 `SUBSCRIPTION_WEBHOOK_URL` 则 POST 推送（飞书/钉钉机器人等）；未配置仅返回报告。
- 页面内「测试今日变化推送」按钮可手动触发查看报告。
- 建表：`scripts/setup_turso.sql` 或 `sync_to_turso.py` 同步时自动建 `subscriptions`。

## 合规与防护
- 页脚标注数据来源为番茄小说公开榜单，声明「仅供作者参考分析，与平台官方无关」。
- `/api/*` 已加轻量限流（120 次/分钟/IP）；生产高并发建议换 Redis/Upstash。
- 只读接口加 `Cache-Control: s-maxage`，提升公网访问性能。

## 环境变量
| 变量 | 说明 | 默认 |
|---|---|---|
| `DATABASE_URL` | Turso libsql URL；不设置则用本地 `file:../fanqie_rank.db` | 本地文件 |
| `TURSO_AUTH_TOKEN` | Turso 访问令牌 | 空 |
| `ADMIN_PASSWORD` | 管控后台登录密码（**必填启用后台**） | 空 |
| `ADMIN_SECRET` | 会话签名密钥（生产必设） | 开发默认 |
| `ALLOW_COLLECT_ON_SERVER` | 是否允许网页端直接触发 Python 采集 | 关 |
| `COLLECT_PYTHON` | 采集用 Python 解释器 | `python` |
| `NEXT_PUBLIC_SITE_URL` | 站点域名（sitemap/robots 用） | 占位域名 |
| `SUBSCRIPTION_WEBHOOK_URL` | 每日变化报告推送地址（飞书/钉钉机器人等）；留空则不推送 | 空 |

## 部署 checklist（Vercel + Turso）
1. Turso 建库，控制台执行 `scripts/setup_turso.sql`（或首次运行 sync 脚本自动建表）。
2. 本地采集（WorkBuddy 自动化 / 任务计划每日 15:30 跑 `src/pipeline.py`）→ `python scripts/sync_to_turso.py` 推送（或 push 触发 GitHub Actions 自动同步，需配 Secrets）。
3. Vercel 导入仓库，Framework=Next.js，根目录 `web`；环境变量见 `.env.example`。
4. `vercel.json` 两条 Cron：15:30 `/api/cron/refresh`（清缓存）、15:45 `/api/cron/notify`（订阅变化推送）。
5. 访问 `/` 看板、`/search` 搜索、`/book/[id]` 详情、`/subscriptions` 订阅、`/admin` 管控。

## 已实现（Phase 1–6 三期，编译与运行时均已验证）
- 采集：74 榜全量、字体反爬绕过、每日 15:30 自动化（WorkBuddy + 本机任务计划），多日快照持续累积中（SQLite WAL + busy_timeout，采集与 Web 读写互不阻塞）。
- 看板：KPI（数据日期/总在读/书目数，含相对前一日环比涨跌）/ ① 赛道机会矩阵（X=竞争烈度·新书榜书数，Y=读者倍数·阅读榜篇均÷新书榜篇均；四色象限 蓝海/红海/热门/冷门 + 读图指南，`classifyQuadrant` 统一矩阵与榜单口径；全部/女频/男频 Tab 切换视角）/ 推荐赛道蓝海榜（仅取真蓝海象限，女/男频各 Top10 分栏）/ ② 标题高频词（jieba 真分词 + 网文词表）/ ③ 跨日趋势动量（新书榜/阅读榜可切换对照；升温赛道卡片 → 下钻同分类对标黑马书）/ 交互榜单浏览器（ECharts 暗色）。
- 历史回看：快照日历（DateBar）按日期翻看任意历史快照，`?date=YYYY-MM-DD` 驱动 KPI/矩阵/标题/趋势/榜单浏览器全站切换。
- 网站：Next.js + Turso，公开面向作者；管控后台；单书详情；订阅与变化提醒；合规与限流；CI 自动同步 Turso。
- 移动端响应式已覆盖（顶部导航折叠为水平滚动，表格横向滚动）。
- 构建：`next build` 通过，21 条路由全部生成；`tsc --noEmit` 类型检查通过。
  （注意：本 WorkBuddy 沙箱的安全钩子会拦截 `.next/trace` 清理，build/dev 需关闭沙箱运行；本机/Vercel 无此问题。）
