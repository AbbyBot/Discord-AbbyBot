import { createContext, useContext } from "react";

import type { Guild, Meta, Profile } from "./api";

export interface Session {
  user: Profile;
  meta: Meta;
  guilds: Guild[];
}

export const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (session === null) throw new Error("useSession needs a signed-in page");
  return session;
}
