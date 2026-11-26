"use client";
import { useCallback, useEffect, useState } from "react";

export type AsyncState<T> =
  | { status: "loading" }
  | { status: "error"; error: string }
  | { status: "ready"; data: T };

/** Load data with explicit loading, error and ready states, plus reload and local set. */
export function useAsync<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const [state, setState] = useState<AsyncState<T>>({ status: "loading" });

  const reload = useCallback(async () => {
    setState({ status: "loading" });
    try {
      setState({ status: "ready", data: await load() });
    } catch (e) {
      setState({ status: "error", error: e instanceof Error ? e.message : "Something went wrong" });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    void reload();
  }, [reload]);

  const set = (data: T) => setState({ status: "ready", data });
  return { state, reload, set };
}
