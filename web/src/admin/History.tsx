import { useCallback, useRef, useState } from "react";

import { ApiError } from "../api";
import { ErrorNotice } from "../components/feedback";
import { RowsSkeleton } from "../components/Skeleton";
import { useI18n } from "../i18n";
import { adminApi, type BlockedServer } from "./api";
import { fill, useCopy } from "./copy";
import { Pager } from "./pieces";
import { useAdminLoad } from "./useAdminLoad";

function useMoment() {
  const { locale } = useI18n();
  return (at: string) =>
    new Date(at).toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });
}

function Blocked({ server, onUnblocked }: { server: BlockedServer; onUnblocked: () => void }) {
  const c = useCopy();
  const { errorText } = useI18n();
  const moment = useMoment();
  const dialog = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function unblock() {
    if (busy) return;
    setBusy(true);
    try {
      await adminApi.unblock(server.id);
      onUnblocked();
    } catch (error) {
      setProblem(error instanceof ApiError ? error.code : "unexpected");
      setBusy(false);
    }
  }

  return (
    <li className="entry">
      <div>
        <strong>{server.name}</strong>
        <p>{server.reason}</p>
        <p className="hint">
          {server.id} · {moment(server.blocked_at)}
        </p>
      </div>
      <button type="button" className="button" onClick={() => dialog.current?.showModal()}>
        {c.unblock}
      </button>
      <dialog ref={dialog} className="dialog" aria-label={c.unblock}>
        <h2>{fill(c.unblock_question, { server: server.name })}</h2>
        <p>{c.unblock_text}</p>
        {problem && (
          <p className="problem" role="alert">
            {errorText(problem)}
          </p>
        )}
        <div className="actions">
          <button type="button" className="button quiet" onClick={() => dialog.current?.close()}>
            {c.cancel}
          </button>
          <button type="button" className="button primary" aria-disabled={busy} onClick={unblock}>
            {c.unblock}
          </button>
        </div>
      </dialog>
    </li>
  );
}

export function HistoryPage({ onLocked }: { onLocked: () => void }) {
  const c = useCopy();
  const moment = useMoment();
  const [page, setPage] = useState(0);
  const blocks = useAdminLoad(adminApi.blocks, onLocked);
  const history = useAdminLoad(
    useCallback(() => adminApi.history(page), [page]),
    onLocked,
  );
  const error = blocks.error ?? history.error;
  const reload = () => {
    blocks.reload();
    history.reload();
  };

  return (
    <>
      <header className="section-heading">
        <h1>{c.history}</h1>
        <p className="muted">{c.history_text}</p>
      </header>
      {error ? (
        <ErrorNotice code={error.code} onRetry={reload} />
      ) : !blocks.data || !history.data ? (
        <RowsSkeleton />
      ) : (
        <>
          <h2>{c.blocked_servers}</h2>
          {blocks.data.length === 0 ? (
            <p className="panel">{c.no_blocks}</p>
          ) : (
            <ul className="servers">
              {blocks.data.map((server) => (
                <Blocked key={server.id} server={server} onUnblocked={reload} />
              ))}
            </ul>
          )}
          <h2>{c.actions}</h2>
          {history.data.total === 0 ? (
            <p className="panel">{c.no_actions}</p>
          ) : (
            <ul className="servers">
              {history.data.actions.map((entry) => (
                <li key={entry.id} className="entry">
                  <div>
                    <strong>
                      {c.action[entry.action]}: {entry.server_name}
                    </strong>
                    {entry.reason && <p>{entry.reason}</p>}
                    <p className="hint">
                      {fill(c.by, { name: entry.admin_name, id: entry.admin_id })} ·{" "}
                      {moment(entry.at)} · {entry.server_id}
                    </p>
                  </div>
                  <span className="outcome" data-outcome={entry.outcome}>
                    {c.outcome[entry.outcome]}
                  </span>
                </li>
              ))}
            </ul>
          )}
          <Pager
            page={page}
            total={history.data.total}
            pageSize={history.data.page_size}
            onPage={setPage}
          />
        </>
      )}
    </>
  );
}
