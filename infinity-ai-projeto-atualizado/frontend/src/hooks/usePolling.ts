import { useCallback, useEffect, useRef, useState } from "react";

/** Carrega dados e repete enquanto `shouldPoll(data)` for verdadeiro. */
export function usePolling<T>(
  load: () => Promise<T>,
  shouldPoll: (data: T) => boolean,
  deps: unknown[],
  intervalMs = 1500,
) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loadRef = useRef(load);
  loadRef.current = load;
  const pollRef = useRef(shouldPoll);
  pollRef.current = shouldPoll;

  const refresh = useCallback(async () => {
    try {
      const d = await loadRef.current();
      setData(d);
      setError(null);
      return d;
    } catch (e) {
      setError((e as Error).message);
      return null;
    }
  }, []);

  useEffect(() => {
    let stop = false;
    let timer: number | undefined;
    const tick = async () => {
      const d = await refresh();
      if (!stop && d && pollRef.current(d)) timer = window.setTimeout(tick, intervalMs);
    };
    tick();
    return () => {
      stop = true;
      window.clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, setData, error, refresh };
}
