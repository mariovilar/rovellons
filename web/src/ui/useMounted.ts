import { useSyncExternalStore } from "react";

const subscribe = () => () => {};

/** False in the static HTML and while hydrating, true after: for output that depends on the
 *  browser (the stored theme), so hydration never mismatches. */
export function useMounted(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}
