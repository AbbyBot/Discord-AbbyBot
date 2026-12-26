import { useCallback, useEffect, useState } from "react";

import { api, type BotStatus } from "./api";

const INTERVAL = 60_000;

/** Whether AbbyBot is connected, checked every minute while the page is visible. Null: unknown. */
export function useBotStatus(): BotStatus | null {
  const [status, setStatus] = useState<BotStatus | null>(null);

  const check = useCallback(() => {
    if (document.hidden) return;
    api.status().then(setStatus, () => setStatus(null));
  }, []);

  useEffect(() => {
    check();
    const timer = setInterval(check, INTERVAL);
    document.addEventListener("visibilitychange", check);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, [check]);

  return status;
}
