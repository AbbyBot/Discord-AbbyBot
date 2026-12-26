import { ArrowRight } from "lucide-react";
import { useCallback } from "react";

import { api, type GuildDetail, type HistoryEntry } from "../api";
import { ErrorNotice } from "../components/feedback";
import { RowsSkeleton } from "../components/Skeleton";
import { type Key, useI18n } from "../i18n";
import { useSession } from "../session";
import { useLoad } from "../useLoad";
import type { SectionProps } from "./sections";

/** A stored value the way people know it: names instead of IDs. */
function useValueText(detail: GuildDetail) {
  const { t } = useI18n();
  const { meta } = useSession();
  const channel = (id: unknown) => {
    const found = detail.channels.find((candidate) => candidate.id === id);
    return found ? `#${found.name}` : t("channel.gone");
  };
  const role = (id: unknown) =>
    detail.roles.find((candidate) => candidate.id === id)?.name ?? t("history.role_gone");

  return (option: string, value: unknown): string => {
    if (typeof value === "boolean") return t(value ? "overview.on" : "overview.off");
    if (option === "locale") return meta.locales[value as keyof typeof meta.locales] ?? "";
    if (option === "events" && value === null) return t("history.all");
    if (option.endsWith("message") && value === null) return t("history.default_message");
    if (value === null && option.endsWith("_at")) return t("moderation.never");
    if (option === "hour") return `${String(value)}:00`;
    if (option === "timeout_minutes") return t(`duration.${String(value)}` as Key);
    if (value === null || (Array.isArray(value) && value.length === 0)) return t("history.none");
    if (option === "channel_id") return channel(value);
    if (Array.isArray(value)) {
      const name = {
        role_ids: role,
        ignored_channel_ids: channel,
        events: (event: unknown) => t(`event.${String(event)}` as Key),
      }[option];
      return value.map(name ?? String).join(", ");
    }
    return String(value);
  };
}

function useModuleName() {
  const { t } = useI18n();
  return (module: string) =>
    module.startsWith("log_")
      ? `${t("section.logs")}: ${t(`logs.${module.slice(4)}` as Key)}`
      : t(`section.${module}` as Key);
}

function Entry({ entry, detail }: { entry: HistoryEntry; detail: GuildDetail }) {
  const { t, locale } = useI18n();
  const valueText = useValueText(detail);
  const moduleName = useModuleName();
  const at = new Date(entry.at);
  return (
    <li>
      <header>
        <strong>{moduleName(entry.module)}</strong>
        <span className="muted">
          {entry.user_name ?? t("history.someone")},{" "}
          <time dateTime={entry.at}>
            {at.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" })}
          </time>
        </span>
      </header>
      <dl>
        {Object.entries(entry.changes).map(([option, [before, after]]) => (
          <div key={option}>
            <dt>{t(`option.${option}` as Key)}</dt>
            <dd>
              <span className="muted">{valueText(option, before)}</span>
              <ArrowRight size={16} aria-label={t("history.to")} />
              <span>{valueText(option, after)}</span>
            </dd>
          </div>
        ))}
      </dl>
    </li>
  );
}

export function HistorySection({ detail }: SectionProps) {
  const { t } = useI18n();
  const { id } = detail.guild;
  const load = useCallback(() => api.history(id), [id]);
  const { data, error, reload } = useLoad(load);
  return (
    <>
      <header className="section-heading">
        <h1>{t("section.history")}</h1>
        <p className="muted">{t("history.text")}</p>
      </header>
      {error ? (
        <ErrorNotice code={error.code} onRetry={reload} />
      ) : !data ? (
        <RowsSkeleton />
      ) : data.length === 0 ? (
        <p className="panel">{t("history.empty")}</p>
      ) : (
        <ul className="history">
          {data.map((entry) => (
            <Entry key={entry.id} entry={entry} detail={detail} />
          ))}
        </ul>
      )}
    </>
  );
}
