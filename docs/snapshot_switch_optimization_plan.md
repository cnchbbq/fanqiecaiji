# 历史快照切换性能优化 · 实施计划

> 目标：消除"切换历史快照特别慢"的体感卡顿。
> 落地顺序（已与用户确认）：**A → B（主）→ C.jieba**
> 已验证事实（基准测试 + 代码核查）：
> - `getOpportunity` 为 N+1：37 个类目 × 2 条 AVG 查询 = 74 条串行，实测 ~41ms；折叠为 2 条 `GROUP BY` ~8ms（5.1×）。
> - `getTitles` 每次切日对当日**全部榜单约 1.5 万条书名**跑 jieba 分词（最重 CPU 开销）；现有 `_titlesCache` 仅缓存"上一次请求的日期"，切不同历史日仍重算。
> - `getTrend` 每次拉 prev+cur 两整日快照（~1.5 万行）。
> - `page.tsx` 为 `force-dynamic` 服务端组件，`DateBar` 用 `router.push("/?date=")` 整页导航 → 每次切日全量 SSR + 全部 ECharts 重绘。

---

## A 层 · 计算提速 + 按日期缓存（快赢，低风险）

### A1 `getOpportunity` 的 N+1 → 2 条 GROUP BY
- 文件：`web/lib/queries.ts`（`getOpportunity`，约 79–124 行）
- 改法：去掉 `SELECT DISTINCT cat_name, channel ...` + `for` 循环内 2 条 `AVG` 的串行结构，改为一次性聚合：
  ```sql
  -- 竞争烈度（新书榜篇均在读）
  SELECT cat_name, channel, AVG(readers) a
  FROM rank_daily WHERE crawl_date=? AND rank_type=1
  GROUP BY cat_name, channel;
  -- 读者倍数分母（阅读榜篇均 + 总在读）
  SELECT cat_name, channel, AVG(readers) a, SUM(readers) s
  FROM rank_daily WHERE crawl_date=? AND rank_type=2
  GROUP BY cat_name, channel;
  ```
  用 `(cat_name||'|'||channel)` 建 map 后合并；迭代口径与原逻辑**严格一致**（仅取 rank_type=2 中存在且 comp>0 的类目），保证 `points / oppTop / 四象限` 输出不变。
- 验收：返回行数、各 `OppPoint` 数值与原实现逐字段比对一致（脚本化 diff）。

### A2 按 `date` 的内存缓存（多日期、带 TTL）
- 新增 `web/lib/cache.ts`：`Map<string, { ts:number; value:any }>` + `withCache(key, ttlMs, fn)`；TTL 建议 5 min。
- 在查询层包裹（供 SSR 与后续 B 的 API 共用）：
  - `getKpi` → key `kpi:${date}`
  - `getOpportunity` → key `opp:${date}`（A1 后已很快，再加缓存近乎 0 计算）
  - `getTrend` → key `trend:${date}`（prev 由 date 推导，键稳定）
  - `getTitles` → key `titles:${date}`，**替换原有单条目 `_titlesCache`**，支持多日期回切命中。
- 说明：数据按日 append-only，某日数据收集后不再变；TTL 仅用于让新采集在数分钟后生效，安全。
- 验收：连续切 5 个不同日期再回切，回切命中缓存、服务端日志无重算（或在 `/api/snapshot` 计时里体现 <5ms）。

---

## B 层（主）· 客户端局部刷新架构（体验质变）

### B1 新增聚合接口 `GET /api/snapshot?date=`
- 文件：`web/app/api/snapshot/route.ts`（新建）
- 复用 `lib/queries` 的 `getKpi/getOpportunity/getTitles/getTrend/allCats` + `latestDate/allDates`，返回单日看板 JSON：
  ```json
  { "dates":[...], "latest":"...", "selected":"...",
    "kpi":{...}, "prevKpi":{...}, "opp":{...}, "titles":{...}, "trend":{...}, "cats":[...] }
  ```
- 继承 A2 缓存（`force-dynamic` 关闭默认缓存，靠 `withCache` 生效）。
- `dates/latest` 一并返回，前端日历无需额外请求。

### B2 首页改为"服务端首屏 + 客户端 Dashboard 壳"
- `web/app/page.tsx`：保留为服务端组件，仅做**首屏 SSR**（读 `?date` 初始数据 + `dates/latest`），把看板主体抽成客户端组件 `<Dashboard initial={...} dates latest />`。
- 新建 `web/components/Dashboard.tsx`（`"use client"`）：持有 `selected` 状态；`selected` 变化时 `fetch('/api/snapshot?date='+selected)` → `setState`；把新数据下发给现有 `OpportunityChart / HBar / TrendMomentum / BooksTable / KPI 卡片`。
- `web/components/DateBar.tsx`：由"自导航"改为**受控**——移除 `router.push`，改为接收 `onSelect(date)` 回调（由 `Dashboard` 注入），点击即改 `selected`（不再整页刷新）。
- `BooksTable` 已是客户端组件、走 `/api/books?date=`，保持；由 `Dashboard` 把 `selected` 透传即可。

### B3 组件增量更新校验
- 确认 `OpportunityChart / TrendMomentum / HBar` 以 `data` 为 `useEffect` 依赖调用 `setOption`（而非每次卸载重 `init`），保证道具变化是**原地更新**而非整图重建。
- 验收：切日时 Network 仅出现 `/api/snapshot`（无整页 document 请求）；各面板数据正确刷新；ECharts 无整块闪白。

---

## C 层 · jieba 词频物化（治最重 CPU，按需最后做）

### C1 新增表 `titles_daily`
- 位置：`src/store.py` 的 `SCHEMA` 追加：
  ```sql
  CREATE TABLE IF NOT EXISTS titles_daily (
    crawl_date TEXT, channel INTEGER, word TEXT, cnt INTEGER,
    PRIMARY KEY (crawl_date, channel, word)
  );
  ```
- 存储每 (日期, 频道) 的 Top-N 词频（N=20，与现 `getTitles` 输出一致）。

### C2 采集管线预计算
- `src/pipeline.py`：每日 `insert_snapshot` 写入完成后，对该日全部书名跑一次 jieba（复用 `titles.ts` 的 `USER_DICT`/`STOP2`/`CJK` 规则，迁移到 `src/` 侧 Python 实现或共享常量），`upsert` 进 `titles_daily`。
- 仅每日跑一次，彻底移出 Web 热路径。

### C3 历史回填脚本
- 新建 `src/backfill_titles.py`：遍历 `rank_daily` 已有日期，逐日计算并写入 `titles_daily`（幂等 `INSERT OR REPLACE`）。

### C4 `getTitles` 改读表
- `web/lib/titles.ts`：`getTitles(db, date)` 改为 `SELECT word, cnt FROM titles_daily WHERE crawl_date=? AND channel=? ORDER BY cnt DESC LIMIT 20`；
- **过渡兜底**：若某日无物化数据（未回填/新采集前），回退到现 jieba 实时计算并打 `console.warn`，保证不白屏；回填完成后热路径即为零 jieba。

---

## 改动文件清单
| 层 | 文件 | 动作 |
|---|---|---|
| A1 | `web/lib/queries.ts` | 改 `getOpportunity` 为 GROUP BY |
| A2 | `web/lib/cache.ts`（新）、`web/lib/queries.ts` | 新增缓存 + 包裹 4 个查询 |
| B1 | `web/app/api/snapshot/route.ts`（新） | 聚合接口 |
| B2 | `web/app/page.tsx`、`web/components/Dashboard.tsx`（新）、`web/components/DateBar.tsx` | 首页壳化 + DateBar 受控 |
| B3 | `web/components/OpportunityChart.tsx`、`TrendMomentum.tsx`、`HBar.tsx` | 校验增量更新 |
| C1 | `src/store.py` | 加 `titles_daily` 表 |
| C2 | `src/pipeline.py` | 采集时预计算词频 |
| C3 | `src/backfill_titles.py`（新） | 历史回填 |
| C4 | `web/lib/titles.ts` | 改读 `titles_daily` + 兜底 |

## 验证与回归
1. **正确性**：选 3 个历史日，对比改前/改后 `opp.points`、`titles.female/male`、`trend` 逐字段一致（脚本 diff）。
2. **性能**：本地 `next dev` 下，A 后单切日服务端计算 <30ms；B 后切日仅 `/api/snapshot` 一次请求、体感 <50ms（命中缓存趋近于 0）。
3. **无回归**：KPI 环比、蓝海/红海四象限配色与 Top10 口径、趋势动量、订阅变化均与原版一致（用户硬约束）。
4. **采集独立**：每日 15:30 自动化采集不受影响；C 回填脚本可独立运行。

## 风险与回滚
- B 改动面最大（首页架构）：通过"首屏仍 SSR + 客户端接管"渐进，可保留 `?date` 直链等价性；若出问题，`page.tsx` 回退到原 server-component 实现即可。
- C 涉及 schema 迁移 + 采集管线：先 C1+C3 建表回填（不改读路径），再 C4 切换读取；任一步可单独回滚。
- 全程保留现有 `force-dynamic` 与 `s-maxage` 头部语义。

## 里程碑（建议提交节奏）
- M1：A1+A2（快赢，最小风险，立竿见影）
- M2：B1+B2+B3（主方案，体验质变）
- M3：C1→C4（最后做，移出 jieba 热路径）
