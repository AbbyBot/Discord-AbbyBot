import "./admin.css";

import { Bug, History, LayoutDashboard, ListChecks, Lock, LogIn, Server, SquareSlash } from "lucide-react";
import { type FormEvent, lazy, type ReactNode, useId, useState } from "react";
import { Link, NavLink, Route, Routes } from "react-router";

import { ApiError } from "../api";
import { ErrorNotice } from "../components/feedback";
import { LanguagePicker } from "../components/LanguagePicker";
import { useI18n } from "../i18n";
import { useLoad } from "../useLoad";
import { adminApi, type Gate } from "./api";
import { CommandsPage } from "./Commands";
import { fill, useCopy } from "./copy";
import { ErrorsPage } from "./Errors";
import { HistoryPage } from "./History";
import { JobsPage } from "./Jobs";
import { OverviewPage } from "./Overview";
import { ServersPage } from "./Servers";

const Site = lazy(() => import("../site/Site"));

function Entrance({ children }: { children: ReactNode }) {
  const c = useCopy();
  return (
    <main className="entrance">
      <div className="panel">
        <header>
          <Link to="/" className="brand">
            <img src="/abby.png" alt="" />
            AbbyBot
          </Link>
          <LanguagePicker hideLabel />
        </header>
        <h1>{c.title}</h1>
        {children}
      </div>
    </main>
  );
}

function PasswordForm({ name, onEnter }: { name: string; onEnter: (gate: Gate) => void }) {
  const c = useCopy();
  const { errorText } = useI18n();
  const id = useId();
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const explain = (error: unknown) => {
    if (!(error instanceof ApiError)) return errorText("unexpected");
    if (error.code === "wrong_password") return c.wrong_password;
    if (error.code === "too_many_attempts") {
      return fill(c.too_many_attempts, { minutes: Math.ceil((error.retryAfter ?? 60) / 60) });
    }
    return errorText(error.code);
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      onEnter(await adminApi.enter(password));
    } catch (error) {
      setProblem(explain(error));
      setPassword("");
      setBusy(false);
    }
  }

  return (
    <form className="stack" onSubmit={submit}>
      <p>
        <strong>{fill(c.hello, { name })}</strong>
        <br />
        <span className="muted">{c.password_text}</span>
      </p>
      <div className="field">
        <label htmlFor={id}>{c.password}</label>
        <input
          id={id}
          type="password"
          autoComplete="current-password"
          autoFocus
          required
          maxLength={200}
          value={password}
          aria-describedby={problem ? `${id}-problem` : undefined}
          onChange={(event) => setPassword(event.target.value)}
        />
      </div>
      {problem && (
        <p id={`${id}-problem`} className="notice" role="alert">
          {problem}
        </p>
      )}
      <button type="submit" className="button primary" disabled={busy}>
        {busy ? c.entering : c.enter}
      </button>
    </form>
  );
}

function Panel({ onClose }: { onClose: () => void }) {
  const c = useCopy();
  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/admin" className="brand">
            <img src="/abby.png" alt="" />
            <span>{c.title}</span>
          </Link>
          <div className="admin-tools">
            <LanguagePicker hideLabel />
            <button
              type="button"
              className="button"
              onClick={() => adminApi.close().then(onClose, onClose)}
            >
              <Lock size={18} />
              {c.close}
            </button>
          </div>
        </div>
      </header>
      <div className="page admin-page" data-nav>
        <nav className="sidenav" aria-label={c.nav}>
          <ul>
            <li>
              <NavLink to="/admin" end>
                <LayoutDashboard size={18} />
                {c.overview}
              </NavLink>
            </li>
            <li>
              <NavLink to="/admin/servers">
                <Server size={18} />
                {c.servers}
              </NavLink>
            </li>
            <li>
              <NavLink to="/admin/errors">
                <Bug size={18} />
                {c.errors}
              </NavLink>
            </li>
            <li>
              <NavLink to="/admin/commands">
                <SquareSlash size={18} />
                {c.commands}
              </NavLink>
            </li>
            <li>
              <NavLink to="/admin/jobs">
                <ListChecks size={18} />
                {c.jobs}
              </NavLink>
            </li>
            <li>
              <NavLink to="/admin/history">
                <History size={18} />
                {c.history}
              </NavLink>
            </li>
          </ul>
        </nav>
        <main>
          <Routes>
            <Route path="admin" element={<OverviewPage onLocked={onClose} />} />
            <Route path="admin/servers" element={<ServersPage onLocked={onClose} />} />
            <Route path="admin/errors" element={<ErrorsPage onLocked={onClose} />} />
            <Route path="admin/commands" element={<CommandsPage onLocked={onClose} />} />
            <Route path="admin/jobs" element={<JobsPage onLocked={onClose} />} />
            <Route path="admin/history" element={<HistoryPage onLocked={onClose} />} />
          </Routes>
        </main>
      </div>
    </>
  );
}

export default function Admin() {
  const c = useCopy();
  const { t } = useI18n();
  const { data, error, reload } = useLoad(adminApi.gate);
  const [entered, setEntered] = useState<Gate | null>(null);
  const gate = entered ?? data;

  if (gate?.open) {
    return (
      <Panel
        onClose={() => {
          setEntered(null);
          reload(); // it also notices when the session, or the access, is over
        }}
      />
    );
  }
  if (gate) {
    return (
      <Entrance>
        <PasswordForm name={gate.name} onEnter={setEntered} />
      </Entrance>
    );
  }
  if (error?.status === 401) {
    return (
      <Entrance>
        <p className="muted">{c.login}</p>
        <a className="button primary" href={adminApi.loginUrl}>
          <LogIn size={18} />
          {t("login.button")}
        </a>
      </Entrance>
    );
  }
  if (error?.status === 404) return <Site />; // which does not know this address
  if (error) {
    return (
      <div className="centered">
        <ErrorNotice code={error.code} onRetry={reload} />
      </div>
    );
  }
  return null;
}
