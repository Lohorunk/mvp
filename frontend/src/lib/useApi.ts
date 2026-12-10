import { useEffect, useState } from "react";

export function useApi<T>(fetcher: (() => Promise<T>) | null, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!fetcher) return;
    let alive = true;
    setLoading(true);
    setError(null);
    fetcher()
      .then((d) => alive && setData(d))
      .catch((e: Error) => alive && setError(e.message))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, error, loading };
}

/** Для текущего периода данные приходят автоматически: экран перезапрашивает их раз в 5 минут. */
export function useLiveTick(live: boolean, everyMs = 5 * 60 * 1000) {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!live) return;
    const t = window.setInterval(() => setTick((v) => v + 1), everyMs);
    return () => window.clearInterval(t);
  }, [live, everyMs]);
  return tick;
}
