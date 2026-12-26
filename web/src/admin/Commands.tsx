import { useCallback, useState } from "react";

import { ErrorNotice } from "../components/feedback";
import { RowsSkeleton } from "../components/Skeleton";
import { useI18n } from "../i18n";
import { adminApi, PERIODS, type Period } from "./api";
import { useCopy } from "./copy";
import { useAdminLoad } from "./useAdminLoad";

export function CommandsPage({ onLocked }: { onLocked: () => void }) {
  const c = useCopy();
  const { locale } = useI18n();
  const [days, setDays] = useState<Period>(7);
  const load = useCallback(() => adminApi.commands(days), [days]);
  const { data, error, reload } = useAdminLoad(load, onLocked);
  const number = (value: number) => value.toLocaleString(locale);

  return (
    <>
      <header className="section-heading">
        <h1>{c.commands}</h1>
        <p className="muted">{c.commands_text}</p>
      </header>
      <div className="server-filters actions">
        {PERIODS.map((period) => (
          <button
            key={period}
            type="button"
            className="button"
            aria-pressed={days === period}
            onClick={() => setDays(period)}
          >
            {c.period[period]}
          </button>
        ))}
      </div>
      {error ? (
        <ErrorNotice code={error.code} onRetry={reload} />
      ) : !data ? (
        <RowsSkeleton />
      ) : data.length === 0 ? (
        <p className="panel">{c.no_commands}</p>
      ) : (
        <>
          <table className="usage">
            <thead>
              <tr>
                <th scope="col">{c.command}</th>
                <th scope="col">{c.uses}</th>
                <th scope="col">{c.refused}</th>
                <th scope="col">{c.failed}</th>
              </tr>
            </thead>
            <tbody>
              {data.map(({ command, done, refused, failed }) => (
                <tr key={command}>
                  <th scope="row">/{command}</th>
                  <td>{number(done + refused + failed)}</td>
                  <td>{number(refused)}</td>
                  <td data-failed={failed > 0}>{number(failed)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="hint">{c.refused_text}</p>
        </>
      )}
    </>
  );
}
