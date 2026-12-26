import { useEffect } from "react";

import { type Loaded, useLoad } from "../useLoad";

/** Like `useLoad`, but goes back to the entrance when the panel is no longer open. */
export function useAdminLoad<T>(load: () => Promise<T>, onLocked: () => void): Loaded<T> {
  const loaded = useLoad(load);
  const locked = loaded.error !== null && [401, 403, 404].includes(loaded.error.status);
  useEffect(() => {
    if (locked) onLocked();
  }, [locked]);
  return locked ? { ...loaded, error: null } : loaded;
}
