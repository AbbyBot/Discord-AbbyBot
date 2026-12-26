import { CircleCheck, CircleX, RefreshCw, TriangleAlert } from "lucide-react";
import { Link } from "react-router";

import { ErrorNotice } from "../components/feedback";
import { RowsSkeleton } from "../components/Skeleton";
import { useI18n } from "../i18n";
import { adminApi, type ServiceName } from "./api";
import { fill, useCopy } from "./copy";
import { useAdminLoad } from "./useAdminLoad";

const SERVICES: ServiceName[] = ["bot", "worker", "database", "redis", "storage"];

export function OverviewPage({ onLocked }: { onLocked: () => void }) {
  const c = useCopy();
  const { locale } = useI18n();
  const { data, error, reload } = useAdminLoad(adminApi.overview, onLocked);
  const number = (value: number) => value.toLocaleString(locale);

  return (
    <>
      <header className="section-heading with-action">
        <h1>{c.overview}</h1>
        <p className="muted">{c.overview_text}</p>
        <div className="actions">
          <button type="button" className="button" onClick={reload}>
            <RefreshCw size={18} />
            {c.refresh}
          </button>
        </div>
      </header>
      {error ? (
        <ErrorNotice code={error.code} onRetry={reload} />
      ) : !data ? (
        <RowsSkeleton />
      ) : (
        <>
          <h2>{c.services}</h2>
          <ul className="services">
            {SERVICES.map((name) => {
              const works = data.services[name];
              const Icon = works ? CircleCheck : CircleX;
              return (
                <li key={name} data-works={works}>
                  <Icon size={20} />
                  <strong>{c.service[name]}</strong>
                  <span>
                    {works ? c.works : c.fails}
                    {name === "bot" && data.latency_ms !== null && (
                      <> · {fill(c.latency, { ms: data.latency_ms })}</>
                    )}
                  </span>
                </li>
              );
            })}
          </ul>
          {data.errors_lately > 0 && (
            <p className="notice admin-errors">
              <TriangleAlert size={18} />
              <span>
                {fill(c.errors_lately, { count: number(data.errors_lately) })}{" "}
                <Link to="/admin/errors">{c.see_errors}</Link>
              </span>
            </p>
          )}
          <dl className="stats">
            <div>
              <dt>{c.servers}</dt>
              <dd>{number(data.servers)}</dd>
            </div>
            <div>
              <dt>{c.members}</dt>
              <dd>{number(data.members)}</dd>
            </div>
            <div>
              <dt>{c.joined_lately}</dt>
              <dd>{number(data.joined_lately)}</dd>
            </div>
          </dl>
          <p className="hint">
            {c.languages}: {number(data.languages.es ?? 0)} español,{" "}
            {number(data.languages.en ?? 0)} English
          </p>
          {data.left > 0 && <p className="hint">{fill(c.left, { count: number(data.left) })}</p>}
          <p className="hint">{fill(c.version, { version: data.version })}</p>
        </>
      )}
    </>
  );
}
