// 历史快照切换优化 · C 层词频预计算（node-rs 桥）
//
// 作用：把"jieba 书名分词统计词频"从重路径（Web 每次切日实时算）挪到采集时预计算。
// 本脚本是预计算侧的唯一分词实现，**与 web/lib/titles.ts 的 jieba 规则严格保持一致**
// （USER_DICT / STOP2 / CJK / 过滤条件 / Top-20），改一处必须同步另一处，否则
// titles_daily 物化数据会与 Web 端兜底分词产生漂移。
//
// 为什么复用 @node-rs/jieba（而不是 Python jieba）：
//   - 沙箱 pip 安装 jieba 被 safe-delete 拦截，装不上；
//   - 复用 Web 同款分词器可保证 C4 改读表后 titles 榜单与历史"逐字段一致"。
//
// 调用方式（由 src/titles_freq_bridge.py 通过 subprocess 调用）：
//   echo '{"rows":[["书名",0],["书名2",1]]}' | node web/lib/titles_freq_node.mjs
//   -> stdout: {"female":[{"word","count"}...20],"male":[...]}

import { pathToFileURL } from "node:url";
import { Jieba } from "@node-rs/jieba";
// 注意：纯 node ESM 不自动补全子路径扩展名，必须写 .js；
// web/lib/titles.ts 用 "@node-rs/jieba/dict"（TS/Next 解析器会补全），此处与之等价。
import { dict } from "@node-rs/jieba/dict.js";

// —— 与 web/lib/titles.ts 的 USER_DICT 保持一致 ——
const USER_DICT = [
  "快穿","穿书","穿成","重生","求生","末世","盗墓","系统","女配","男主",
  "恶毒","开局","无敌","修仙","赘婿","战神","种田","团宠","反派","签到",
  "神豪","医妃","农门","王妃","皇后","将军","嫡女","全能","最强","全民",
  "直播","穿越","游戏","玄幻","都市","灵气","复苏","神医","弃少","甜宠",
  "总裁","豪门","闪婚","病娇","奶爸","奶妈","龙傲天","女强","男强","双强",
  "萌宝","小說","废柴","逆袭","炮灰","替身","白月光","黑莲花","读心术",
  "无限流","基建","苟住","摆烂","躺平","打工","摆摊","鉴宝","风水","医品",
  "农女","旺夫","锦鲤","万人迷","攻略","绑定","宿主","金手指","外挂","满级",
]
  .map((w) => `${w} 1000 n`)
  .join("\n");

let _jieba = null;
function getJieba() {
  if (!_jieba) {
    const buf = Buffer.concat([Buffer.from(dict), Buffer.from(USER_DICT, "utf-8")]);
    _jieba = Jieba.withDict(new Uint8Array(buf));
  }
  return _jieba;
}

// —— 与 web/lib/titles.ts 的过滤规则保持一致 ——
const CJK = /[㐀-鿿]/;
const STOP2 = new Set([
  "我们","你们","他们","什么","怎么","一个","自己","可以","已经","因为",
  "所以","这个","那个","不是","就是","还是","这么","那么","一样","时候",
  "没有","一些","这些","那些","起来","出来","过来","里面","的话","成为",
  "对于","以及","并且","进行","通过","由于","因此","一座",
]);

/**
 * 对 [(title, channel), ...] 分词，返回女频/男频各自 Top-20 词频。
 * channel: 0=女频, 1=男频（其它值归入男频）
 */
export function computeTitlesFreq(rows) {
  const female = new Map();
  const male = new Map();
  const jieba = getJieba();
  for (const r of rows) {
    const title = r && r[0];
    const ch = r && r[1];
    if (!title) continue;
    const m = ch === 0 ? female : male;
    const toks = jieba.cut(title);
    for (const w of toks) {
      if (w.length < 2) continue; // 丢弃单字
      if (![...w].every((c) => CJK.test(c))) continue; // 丢弃含标点/数字/英文的碎片
      if (STOP2.has(w)) continue;
      m.set(w, (m.get(w) || 0) + 1);
    }
  }
  const top = (m) =>
    [...m.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 20)
      .map(([word, count]) => ({ word, count }));
  return { female: top(female), male: top(male) };
}

const isMain =
  process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
if (isMain) {
  // 关键：不能 `raw += chunk`——Buffer 隐式 toString 会在多字节字符被 stream 边界
  // 拆分时（大 payload 经管道分片到达）把半截 UTF-8 字节解码成替换字符 U+FFFD，
  // 导致中文书名分词缺字（例如「求生」少一个「生」）。必须先收集完整字节再一次性解码。
  const chunks = [];
  process.stdin.on("data", (d) => chunks.push(d));
  process.stdin.on("end", () => {
    try {
      const raw = Buffer.concat(chunks).toString("utf-8");
      const { rows } = JSON.parse(raw || "{}");
      process.stdout.write(JSON.stringify(computeTitlesFreq(rows || [])));
    } catch (e) {
      process.stderr.write("TITLES_FREQ_ERR " + (e && e.message));
      process.exit(1);
    }
  });
}
