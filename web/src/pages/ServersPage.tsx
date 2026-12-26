import { CircleCheck, Plus, Settings2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import { api, type Guild } from "../api";
import { GuildIcon } from "../components/Avatar";
import type { RemovedFrom } from "../components/RemoveBot";
import { Shell } from "../components/Shell";
import { SyncButton } from "../components/SyncButton";
import { guildBannerUrl } from "../cdn";
import { useI18n } from "../i18n";
import { useSession } from "../session";

function GuildCard({ guild }: { guild: Guild }) {
  const { t, locale } = useI18n();
  const { meta } = useSession();
  const banner = guildBannerUrl(guild);
  const number = (value: number) => value.toLocaleString(locale);
  return (
    <li className="guild-card">
      <div
        className="guild-banner"
        style={banner ? { backgroundImage: `url("${banner}")` } : undefined}
      />
      <GuildIcon guild={guild} />
      <h3>{guild.name}</h3>
      {guild.members !== null && (
        <p className="guild-counts">
          {guild.online !== null && (
            <span className="online">{t("servers.online", { count: number(guild.online) })}</span>
          )}
          <span>{t("servers.members", { count: number(guild.members) })}</span>
        </p>
      )}
      {guild.has_bot ? (
        <Link className="button primary" to={`/servers/${guild.id}`}>
          <Settings2 size={18} />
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
          <Plus size={18} />
          {t("servers.add")}
          <span className="visually-hidden"> {guild.name}</span>
        </a>
      )}
    </li>
  );
}

/** Set when coming from removing AbbyBot. Forgotten by the browser, so a reload does not repeat it. */
function useRemovedFrom(): RemovedFrom | null {
  const { state } = useLocation() as { state: { removed?: RemovedFrom } | null };
  const navigate = useNavigate();
  const [removed] = useState(state?.removed ?? null);
  useEffect(() => {
    if (state?.removed) navigate(".", { replace: true, state: null });
  }, [state, navigate]);
  return removed;
}

export function ServersPage() {
  const removed = useRemovedFrom();
  const { t } = useI18n();
  const { guilds, meta, updateAccount } = useSession();
  const groups = [
    { title: t("servers.with"), items: guilds.filter((guild) => guild.has_bot) },
    { title: t("servers.without"), items: guilds.filter((guild) => !guild.has_bot) },
  ].filter((group) => group.items.length > 0);

  return (
    <Shell>
      {removed && (
        <p className="notice done" role="status">
          <CircleCheck size={20} />
          {t(removed.announced ? "remove.done" : "remove.done_silently", { server: removed.name })}
        </p>
      )}
      <header className="section-heading with-action">
        <h1>{t("servers.title")}</h1>
        <p className="muted">{t(guilds.length ? "servers.text" : "servers.empty")}</p>
        <div className="actions">
          <SyncButton onSync={async () => updateAccount(await api.sync())} />
          <a className="button" href={meta.invite_url} target="_blank" rel="noreferrer">
            <Plus size={18} />
            {t("login.invite")}
          </a>
        </div>
      </header>
      {groups.map((group) => (
        <section key={group.title}>
          <h2>{group.title}</h2>
          <ul className="guild-cards">
            {group.items.map((guild) => (
              <GuildCard key={guild.id} guild={guild} />
            ))}
          </ul>
        </section>
      ))}
      {guilds.some((guild) => !guild.has_bot) && <p className="hint">{t("servers.refresh")}</p>}
    </Shell>
  );
}
