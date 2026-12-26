import { ChevronDown, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useId, useState } from "react";

import type { Modules, Problem } from "../api";
import { ErrorNotice } from "../components/feedback";
import { RowsSkeleton } from "../components/Skeleton";
import { type Key, useI18n } from "../i18n";
import { relativeTime } from "../time";
import { adminApi, type AdminServer } from "./api";
import { fill, useCopy } from "./copy";
import { useAdminLoad } from "./useAdminLoad";

const LANGUAGES = { en: "English", es: "Español" };
const TYPING = 300; // milliseconds without typing before searching

function useModuleName() {
  const { t } = useI18n();
  return (module: keyof Modules) =>
    module.startsWith("log_")
      ? `${t("section.logs")}: ${t(`logs.${module.slice(4)}` as Key)}`
      : t(`section.${module}` as Key);
}

function Row({ server }: { server: AdminServer }) {
  const c = useCopy();
  const { t, locale } = useI18n();
  const moduleName = useModuleName();
  const day = (at: string) =>
    new Date(at).toLocaleDateString(locale, { dateStyle: "medium" });
  const problemText = ({ module, reason, at }: Problem) =>
    t(`problem.${reason}`, { module: moduleName(module), when: relativeTime(at, locale) });

  return (
    <li>
      <details>
        <summary>
          <strong>{server.name}</strong>
          {server.problems.length > 0 && (
            <span className="server-problems">
              <TriangleAlert size={16} />
              {fill(c.problems, { count: server.problems.length })}
            </span>
          )}
          <span className="muted">
            {t("servers.members", { count: server.members.toLocaleString(locale) })}
          </span>
          <ChevronDown size={18} className="picker-arrow" />
        </summary>
        <dl>
          <dt>{c.id}</dt>
          <dd>{server.id}</dd>
          <dt>{c.owner}</dt>
          <dd>{server.owner_id}</dd>
          <dt>{c.language}</dt>
          <dd>{LANGUAGES[server.locale]}</dd>
          <dt>{c.joined}</dt>
          <dd>{day(server.joined_at)}</dd>
          {server.left_at && (
            <>
              <dt>{c.left_at}</dt>
              <dd>{day(server.left_at)}</dd>
            </>
          )}
          <dt>{c.modules}</dt>
          <dd>{server.modules.map(moduleName).join(", ") || c.nothing}</dd>
        </dl>
        {server.problems.map((problem) => (
          <p key={problem.module} className="notice">
            <TriangleAlert size={18} />
            {problemText(problem)}
          </p>
        ))}
      </details>
    </li>
  );
}

export function ServersPage({ onLocked }: { onLocked: () => void }) {
  const c = useCopy();
  const { locale } = useI18n();
  const id = useId();
  const [typed, setTyped] = useState("");
  const [asked, setAsked] = useState({ search: "", left: false, page: 0 });
  const load = useCallback(
    () => adminApi.servers(asked.search, asked.left, asked.page),
    [asked],
  );
  const { data, error, reload } = useAdminLoad(load, onLocked);

  useEffect(() => {
    if (typed === asked.search) return;
    const timer = setTimeout(() => setAsked({ ...asked, search: typed, page: 0 }), TYPING);
    return () => clearTimeout(timer);
  }, [typed, asked]);

  const pages = data ? Math.ceil(data.total / data.page_size) : 0;
  return (
    <>
      <header className="section-heading">
        <h1>{c.servers}</h1>
        <p className="muted">{c.servers_text}</p>
      </header>
      <div className="server-filters">
        <div className="field">
          <label htmlFor={id}>{c.search}</label>
          <input
            id={id}
            type="search"
            maxLength={100}
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
          />
        </div>
        <div className="actions">
          {[false, true].map((left) => (
            <button
              key={String(left)}
              type="button"
              className="button"
              aria-pressed={asked.left === left}
              onClick={() => setAsked({ search: typed, left, page: 0 })}
            >
              {left ? c.gone : c.active}
            </button>
          ))}
        </div>
      </div>
      {error ? (
        <ErrorNotice code={error.code} onRetry={reload} />
      ) : !data ? (
        <RowsSkeleton />
      ) : data.total === 0 ? (
        <p className="panel">{c.none}</p>
      ) : (
        <>
          <p className="hint" role="status">
            {fill(c.found, { count: data.total.toLocaleString(locale) })}
          </p>
          <ul className="servers">
            {data.servers.map((server) => (
              <Row key={server.id} server={server} />
            ))}
          </ul>
          {pages > 1 && (
            <div className="actions">
              <button
                type="button"
                className="button"
                disabled={asked.page === 0}
                onClick={() => setAsked({ ...asked, page: asked.page - 1 })}
              >
                {c.previous}
              </button>
              <button
                type="button"
                className="button"
                disabled={asked.page + 1 >= pages}
                onClick={() => setAsked({ ...asked, page: asked.page + 1 })}
              >
                {c.next}
              </button>
            </div>
          )}
        </>
      )}
    </>
  );
}
