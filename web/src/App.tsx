import { useState } from "react";
import { Navigate, Outlet, Route, Routes, useMatch } from "react-router";

import { api, type Guild, type Meta, type Profile } from "./api";
import { ErrorNotice } from "./components/feedback";
import { GuildSkeleton, PageSkeleton, RowsSkeleton, ServersSkeleton } from "./components/Skeleton";
import { GuildNav, GuildPage } from "./pages/GuildPage";
import { LoginPage } from "./pages/LoginPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ServersPage } from "./pages/ServersPage";
import { type Account, SessionContext } from "./session";
import { useBotStatus } from "./useBotStatus";
import { useLoad } from "./useLoad";

const loadSession = (): Promise<[Profile, Meta, Guild[]]> =>
  Promise.all([api.me(), api.meta(), api.guilds()]);

function SessionSkeleton() {
  const { guildId, section = "overview" } =
    useMatch("/servers/:guildId/:section?")?.params ?? {};
  const profile = useMatch("/profile") !== null;
  if (profile) {
    return (
      <PageSkeleton>
        <RowsSkeleton />
      </PageSkeleton>
    );
  }
  if (!guildId) {
    return (
      <PageSkeleton>
        <ServersSkeleton />
      </PageSkeleton>
    );
  }
  return (
    <PageSkeleton nav={<GuildNav guildId={guildId} />}>
      <GuildSkeleton overview={section === "overview"} />
    </PageSkeleton>
  );
}

function SignedIn() {
  const { data, error, reload } = useLoad(loadSession);
  const bot = useBotStatus();
  const [synced, setSynced] = useState<Partial<Account>>({});
  const [syncReadyAt, setSyncReadyAt] = useState(0);
  if (error?.status === 401) return <Navigate to="/" replace />;
  if (error) {
    return (
      <div className="centered">
        <ErrorNotice code={error.code} onRetry={reload} />
      </div>
    );
  }
  if (!data) return <SessionSkeleton />;
  const [user, meta, guilds] = data;
  return (
    <SessionContext
      value={{
        user,
        guilds,
        ...synced,
        meta,
        bot,
        updateAccount: (change) => setSynced((current) => ({ ...current, ...change })),
        syncReadyAt,
        setSyncReadyAt,
      }}
    >
      <Outlet />
    </SessionContext>
  );
}

export function App() {
  return (
    <Routes>
      <Route index element={<LoginPage />} />
      <Route element={<SignedIn />}>
        <Route path="profile" element={<ProfilePage />} />
        <Route path="servers" element={<ServersPage />} />
        <Route path="servers/:guildId/:section?" element={<GuildPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
