import { createContext, useContext } from "react";

import type { Account, Meta } from "./api";

export type { Account };

export interface Session extends Account {
  meta: Meta;
  /** Show newer data, after a sync. */
  updateAccount: (change: Partial<Account>) => void;
  /** When the next sync is allowed (milliseconds, as in `Date.now()`). */
  syncReadyAt: number;
  setSyncReadyAt: (time: number) => void;
}

export const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (session === null) throw new Error("useSession needs a signed-in page");
  return session;
}
