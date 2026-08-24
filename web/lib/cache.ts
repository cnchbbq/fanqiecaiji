// 按 key 的内存缓存（进程级 Map）。供 SSR 与 API 路由复用，避免切历史快照时重复重算。
//
// 注意：本模块被 `lib/queries` 间接引入，而 `lib/queries` 又被若干 "use client" 组件
// （如 TrendMomentum 取 CH 常量）打进客户端包图。因此此处**不能** import "server-only"，
// 否则客户端打包会因引入 server-only 直接报错。withCache 仅在服务端被调用，客户端不会执行。

type Entry = { ts: number; value: unknown };

const store = new Map<string, Entry>();

// 快照数据按日 append-only，采集后不变；TTL 仅让新采集在数分钟后自然生效。
export const DEFAULT_TTL_MS = 5 * 60 * 1000;

export async function withCache<T>(
  key: string,
  ttlMs: number,
  fn: () => Promise<T>
): Promise<T> {
  const hit = store.get(key);
  const now = Date.now();
  if (hit && now - hit.ts < ttlMs) return hit.value as T;
  const value = await fn();
  store.set(key, { ts: now, value });
  return value;
}

/** 调试/采集后强制生效用：清空全部缓存。TTL 通常已足够，一般无需调用。 */
export function clearCache(): void {
  store.clear();
}
