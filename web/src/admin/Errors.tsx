import { ChevronDown } from "lucide-react";
import { useCallback, useState } from "react";
import { useSearchParams } from "react-router";

import { ErrorNotice } from "../components/feedback";
import { RowsSkeleton } from "../components/Skeleton";
import { useI18n } from "../i18n";
import { relativeTime } from "../time";
import { adminApi, type AdminError } from "./api";
import { fill, useCopy } from "./copy";
import { Pager, SearchField } from "./pieces";
import { useAdminLoad } from "./useAdminLoad";

function Row({ error }: { error: AdminError }) {
  const c = useCopy();
  const { locale } = useI18n();
  const number = (value: number) => value.toLocaleString(locale);
  const moment = (at: string) =>
    new Date(at).toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });

  return (
    <li>
      <details>
        <summary>
          <code>{error.code}</code>
          <strong>
            {error.place}
            <span className="error-type">
              {error.type}
              {error.detail && ` (${error.detail})`}
            </span>
          </strong>
          <span className="muted">
            {fill(c.times, { count: number(error.count) })} ·{" "}
            {relativeTime(Date.parse(error.last_at) / 1000, locale)}
          </span>
          <ChevronDown size={18} className="picker-arrow" />
        </summary>
        <dl>
          {!error.location.startsWith("?") && (
            <>
              <dt>{c.location}</dt>
              <dd>{error.location}</dd>
            </>
          )}
          <dt>{c.source}</dt>
          <dd>{c.service[error.source]}</dd>
          <dt>{c.first_at}</dt>
          <dd>{moment(error.first_at)}</dd>
          <dt>{c.last_at}</dt>
          <dd>
            {moment(error.last_at)} · {fill(c.version, { version: error.version })}
          </dd>
          {error.servers.length > 0 && (
            <>
              <dt>{c.servers}</dt>
              <dd>
                {error.servers.map((server) => (
                  <div key={server.id}>
                    {server.name} ({number(server.count)})
                  </div>
                ))}
              </dd>
            </>
          )}
        </dl>
        <pre tabIndex={0} aria-label={c.trace}>
          {error.trace}
        </pre>
      </details>
    </li>
  );
}

export function ErrorsPage({ onLocked }: { onLocked: () => void }) {
  const c = useCopy();
  const { locale } = useI18n();
  const [linked] = useState(useSearchParams()[0].get("search") ?? ""); // from an alert
  const [asked, setAsked] = useState({ search: linked, page: 0 });
  const load = useCallback(() => adminApi.errors(asked.search, asked.page), [asked]);
  const { data, error, reload } = useAdminLoad(load, onLocked);
  const search = useCallback((text: string) => setAsked({ search: text, page: 0 }), []);

  return (
    <>
      <header className="section-heading">
        <h1>{c.errors}</h1>
        <p className="muted">{c.errors_text}</p>
      </header>
      <div className="server-filters">
        <SearchField label={c.search_errors} initial={linked} onSearch={search} />
      </div>
      {error ? (
        <ErrorNotice code={error.code} onRetry={reload} />
      ) : !data ? (
        <RowsSkeleton />
      ) : data.total === 0 ? (
        <p className="panel">{asked.search.trim() ? c.no_error_matches : c.no_errors}</p>
      ) : (
        <>
          <p className="hint" role="status">
            {fill(c.errors_found, { count: data.total.toLocaleString(locale) })}
          </p>
          <ul className="servers errors">
            {data.errors.map((item) => (
              <Row key={item.code} error={item} />
            ))}
          </ul>
          <Pager
            page={asked.page}
            total={data.total}
            pageSize={data.page_size}
            onPage={(page) => setAsked({ ...asked, page })}
          />
        </>
      )}
    </>
  );
}
