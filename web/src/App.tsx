import { createContext, useContext } from "react";
import { Navigate, Outlet, Route, Routes } from "react-router";

import { api, type Meta, type User } from "./api";
import { ErrorNotice, Loading } from "./components/feedback";
import { TopBar } from "./components/TopBar";
import { GuildPage } from "./pages/GuildPage";
import { LoginPage } from "./pages/LoginPage";
import { ServersPage } from "./pages/ServersPage";
import { useLoad } from "./useLoad";

const MetaContext = createContext<Meta | null>(null);

export function useMeta(): Meta {
  const meta = useContext(MetaContext);
  if (meta === null) throw new Error("useMeta needs a signed-in page");
  return meta;
}

const loadSession = (): Promise<[User, Meta]> => Promise.all([api.me(), api.meta()]);

function SignedIn() {
  const { data, error, reload } = useLoad(loadSession);
  if (error?.status === 401) return <Navigate to="/" replace />;
  if (error) return <ErrorNotice code={error.code} onRetry={reload} />;
  if (!data) return <Loading />;
  const [user, meta] = data;
  return (
    <MetaContext value={meta}>
      <TopBar user={user} />
      <Outlet />
    </MetaContext>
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
