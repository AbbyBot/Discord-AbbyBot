import { useCallback, useState } from "react";

import { api, ApiError, type Warning } from "../api";
import { useI18n } from "../i18n";
import { useLoad } from "../useLoad";
import { ErrorNotice } from "./feedback";
import { RowsSkeleton } from "./Skeleton";

function Row({ warning, onRemove }: { warning: Warning; onRemove: () => Promise<void> }) {
  const { t, locale, errorText } = useI18n();
  const [asking, setAsking] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function remove() {
    if (!asking) {
      setAsking(true);
      return;
    }
    if (removing) return;
    setRemoving(true);
    setProblem(null);
    try {
      await onRemove();
    } catch (error) {
      setProblem(error instanceof ApiError ? error.code : "unexpected");
      setRemoving(false);
      setAsking(false);
    }
  }

  return (
    <li>
      <div>
        <strong>{warning.user_name}</strong>
        <p>{warning.reason ?? <span className="muted">{t("warnings.no_reason")}</span>}</p>
        <p className="hint">
          #{warning.id}, {warning.moderator_name ?? t("history.someone")},{" "}
          <time dateTime={warning.at}>
            {new Date(warning.at).toLocaleString(locale, {
              dateStyle: "medium",
              timeStyle: "short",
            })}
          </time>
        </p>
        {problem && (
          <p className="problem" role="alert">
            {errorText(problem)}
          </p>
        )}
      </div>
      <button
        type="button"
        className="button danger"
        aria-disabled={removing}
        // Changing one's mind: any click elsewhere.
        onBlur={() => !removing && setAsking(false)}
        onClick={remove}
      >
        {t(asking ? "warnings.confirm" : "warnings.remove")}
        <span className="visually-hidden">
          {" "}
          #{warning.id}, {warning.user_name}
        </span>
      </button>
    </li>
  );
}

/** Not part of the settings: warnings are removed right away, without the save bar. */
export function Warnings({ guildId }: { guildId: string }) {
  const { t } = useI18n();
  const load = useCallback(() => api.warnings(guildId), [guildId]);
  const { data, error, reload } = useLoad(load);
  const [removed, setRemoved] = useState<string[]>([]);
  const warnings = data?.filter((warning) => !removed.includes(warning.id));
  return (
    <section className="warnings">
      <h2>{t("warnings.title")}</h2>
      {error ? (
        <ErrorNotice code={error.code} onRetry={reload} />
      ) : !warnings ? (
        <RowsSkeleton />
      ) : warnings.length === 0 ? (
        <p className="panel">{t("warnings.empty")}</p>
      ) : (
        <ul>
          {warnings.map((warning) => (
            <Row
              key={warning.id}
              warning={warning}
              onRemove={async () => {
                await api.removeWarning(guildId, warning.id);
                setRemoved((ids) => [...ids, warning.id]);
              }}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
