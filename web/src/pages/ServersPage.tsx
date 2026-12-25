import { Link, Navigate } from "react-router";

import { useMeta } from "../App";
import { api, type Guild, iconUrl } from "../api";
import { ErrorNotice, Loading } from "../components/feedback";
import { useI18n } from "../i18n";
import { useLoad } from "../useLoad";

export function GuildIcon({ guild }: { guild: Guild }) {
  const url = iconUrl(guild);
  return url ? (
    <img className="guild-icon" src={url} alt="" />
  ) : (
    <span className="guild-icon" aria-hidden="true">
      {guild.name.slice(0, 1).toUpperCase()}
    </span>
  );
}

export function ServersPage() {
  const { t } = useI18n();
  const meta = useMeta();
  const { data: guilds, error, reload } = useLoad(api.guilds);
  if (error?.status === 401) return <Navigate to="/?error=login_required" replace />;
  if (error) return <ErrorNotice code={error.code} onRetry={reload} />;
  if (!guilds) return <Loading />;

  return (
    <main className="page">
      <h1>{t("servers.title")}</h1>
      <p className="muted">{t(guilds.length ? "servers.text" : "servers.empty")}</p>
      <ul className="guilds">
        {guilds.map((guild) => (
          <li key={guild.id} data-inactive={!guild.has_bot || undefined}>
            <GuildIcon guild={guild} />
            <span className="guild-name">{guild.name}</span>
            {guild.has_bot ? (
              <Link className="button primary" to={`/servers/${guild.id}`}>
                {t("servers.configure")}
                <span className="visually-hidden"> {guild.name}</span>
              </Link>
            ) : (
              <a
                className="button"
                href={`${meta.invite_url}&guild_id=${guild.id}`}
                target="_blank"
                rel="noreferrer"
              >
                {t("servers.add")}
                <span className="visually-hidden"> {guild.name}</span>
              </a>
            )}
          </li>
        ))}
      </ul>
      {guilds.some((guild) => !guild.has_bot) && <p className="hint">{t("servers.refresh")}</p>}
    </main>
  );
}
