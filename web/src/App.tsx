import { Navigate, Outlet, Route, Routes } from "react-router";

import { api, type Guild, type Meta, type Profile } from "./api";
import { ErrorNotice, Loading } from "./components/feedback";
import { GuildPage } from "./pages/GuildPage";
import { LoginPage } from "./pages/LoginPage";
import { ServersPage } from "./pages/ServersPage";
import { SessionContext } from "./session";
import { useLoad } from "./useLoad";

const loadSession = (): Promise<[Profile, Meta, Guild[]]> =>
  Promise.all([api.me(), api.meta(), api.guilds()]);

function SignedIn() {
  const { data, error, reload } = useLoad(loadSession);
  if (error?.status === 401) return <Navigate to="/" replace />;
  if (!data) {
    return (
      <div className="centered">
        {error ? <ErrorNotice code={error.code} onRetry={reload} /> : <Loading />}
      </div>
    );
  }
  const [user, meta, guilds] = data;
  return (
    <SessionContext value={{ user, meta, guilds }}>
      <Outlet />
    </SessionContext>
  );
}

export function App() {
  return (
    <Routes>
      <Route index element={<LoginPage />} />
      <Route element={<SignedIn />}>
        <Route path="servers" element={<ServersPage />} />
        <Route path="servers/:guildId/:section?" element={<GuildPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
