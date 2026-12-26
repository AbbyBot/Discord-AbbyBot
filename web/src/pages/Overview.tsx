import {
  Cake,
  ChevronRight,
  CircleCheck,
  DoorOpen,
  Hand,
  Languages,
  type LucideIcon,
  ShieldCheck,
  Sparkles,
  Tags,
  TriangleAlert,
} from "lucide-react";
import { Link } from "react-router";

import type { GuildDetail, LogCategory, Modules, Settings } from "../api";
import { guildBannerUrl } from "../cdn";
import { GuildIcon } from "../components/Avatar";
import { SyncButton } from "../components/SyncButton";
import { type Key, useI18n } from "../i18n";
import { useSession } from "../session";
import { LOG_ICONS, type SectionProps, useMissingForModeration } from "./sections";

type Section = "general" | "welcome" | "goodbye" | "birthday" | "autorole" | "moderation" | "logs";

interface Row {
  key: string;
  /** The setting it stands for, to match delivery problems. */
  module?: keyof Modules;
  section: Section;
  icon: LucideIcon;
  name: string;
  detail: string;
  /** null = not something that is on or off */
  on: boolean | null;
  /** Channel the module posts in, checked for problems while it is on. */
  channel?: string | null;
}

function useRows(detail: GuildDetail, settings: Settings): { title: string; rows: Row[] }[] {
  const { t } = useI18n();
  const { meta } = useSession();
  const { welcome, goodbye, birthday, autorole } = settings.modules;
  const channelName = (id: string | null) => {
    if (id === null) return t("overview.no_channel");
    const channel = detail.channels.find((candidate) => candidate.id === id);
    return channel ? `#${channel.name}` : t("channel.gone");
  };
  const roles = autorole.role_ids.flatMap(
    (id) => detail.roles.find((role) => role.id === id)?.name ?? [],
  );
  const welcomeParts = [
    welcome.enabled && channelName(welcome.channel_id),
    welcome.dm_enabled && t("welcome.dm"),
  ].filter(Boolean);

  const logRow = (category: LogCategory, total: number): Row => {
    const config = settings.modules[`log_${category}`];
    return {
      key: category,
      module: `log_${category}`,
      section: "logs",
      icon: LOG_ICONS[category],
      name: t(`logs.${category}`),
      detail: config.enabled
        ? `${channelName(config.channel_id)}, ${t("overview.events", {
            count: config.events?.length ?? total,
            total,
          })}`
        : t(`logs.${category}_hint`),
      on: config.enabled,
      channel: config.channel_id,
    };
  };

  return [
    {
      title: t("group.members"),
      rows: [
        {
          key: "welcome",
          module: "welcome",
          section: "welcome",
          icon: Hand,
          name: t("section.welcome"),
          detail: welcomeParts.join(", ") || t("welcome.text"),
          on: welcome.enabled || welcome.dm_enabled,
          channel: welcome.enabled ? welcome.channel_id : undefined,
        },
        {
          key: "goodbye",
          module: "goodbye",
          section: "goodbye",
          icon: DoorOpen,
          name: t("section.goodbye"),
          detail: goodbye.enabled ? channelName(goodbye.channel_id) : t("goodbye.text"),
          on: goodbye.enabled,
          channel: goodbye.channel_id,
        },
        {
          key: "birthday",
          module: "birthday",
          section: "birthday",
          icon: Cake,
          name: t("section.birthday"),
          detail: birthday.enabled ? channelName(birthday.channel_id) : t("birthday.text"),
          on: birthday.enabled,
          channel: birthday.channel_id,
        },
        {
          key: "autorole",
          module: "autorole",
          section: "autorole",
          icon: Tags,
          name: t("section.autorole"),
          detail: autorole.enabled ? roles.join(", ") || t("overview.no_roles") : t("autorole.text"),
          on: autorole.enabled,
        },
        {
          key: "moderation",
          section: "moderation",
          icon: ShieldCheck,
          name: t("section.moderation"),
          detail: t("moderation.text"),
          on: settings.modules.moderation.enabled,
        },
      ],
    },
    {
      title: t("section.logs"),
      rows: meta.log_categories.map(({ id, events }) => logRow(id, events.length)),
    },
    {
      title: t("section.general"),
      rows: [
        {
          key: "reactions",
          section: "general",
          icon: Sparkles,
          name: t("general.reactions"),
          detail: t("general.reactions_hint"),
          on: settings.events_enabled,
        },
        {
          key: "locale",
          section: "general",
          icon: Languages,
          name: t("general.locale"),
          detail: meta.locales[settings.locale],
          on: null,
        },
      ],
    },
  ];
}

function relativeTime(seconds: number, locale: string): string {
  const format = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  const minutes = Math.round((seconds - Date.now() / 1000) / 60);
  if (minutes > -60) return format.format(minutes, "minute");
  if (minutes > -24 * 60) return format.format(Math.round(minutes / 60), "hour");
  return format.format(Math.round(minutes / (24 * 60)), "day");
}

/** Things that are turned on but cannot work as they are. */
function useIssues(detail: GuildDetail, settings: Settings, rows: Row[]) {
  const { t, locale } = useI18n();
  const issues: { key: string; section: Section; text: string }[] = [];
  const missingForModeration = useMissingForModeration(detail);
  const { log_moderation, log_server, autorole } = settings.modules;
  const missing = (name: string) => detail.missing_permissions.includes(name);
  if (missing("view_audit_log") && (log_moderation.enabled || log_server.enabled)) {
    issues.push({ key: "audit", section: "logs", text: t("missing.view_audit_log") });
  }
  if (missing("manage_roles") && autorole.enabled) {
    issues.push({ key: "roles", section: "autorole", text: t("missing.manage_roles") });
  }
  if (missingForModeration && settings.modules.moderation.enabled) {
    issues.push({
      key: "moderation",
      section: "moderation",
      text: t("missing.moderation", { permissions: missingForModeration }),
    });
  }
  for (const row of rows) {
    if (!row.on || !row.channel) continue;
    const channel = detail.channels.find((candidate) => candidate.id === row.channel);
    if (channel?.writable) continue;
    issues.push({
      key: row.key,
      section: row.section,
      text: channel
        ? t("overview.no_access", { module: row.name, channel: channel.name })
        : t("overview.gone", { module: row.name }),
    });
  }
  // Failures whose cause is not already listed above.
  for (const problem of detail.problems) {
    const row = rows.find((candidate) => candidate.module === problem.module);
    const explained =
      issues.some((issue) => issue.key === row?.key) ||
      (problem.module === "autorole" && missing("manage_roles"));
    if (!row?.on || explained) continue;
    issues.push({
      key: row.key,
      section: row.section,
      text: t(`problem.${problem.reason}`, {
        module: row.name,
        when: relativeTime(problem.at, locale),
      }),
    });
  }
  return issues;
}

export function OverviewSection({ detail, settings, sync }: SectionProps) {
  const { t, locale } = useI18n();
  const { bot } = useSession();
  const { guild } = detail;
  const groups = useRows(detail, settings);
  const rows = groups.flatMap((group) => group.rows);
  const issues = useIssues(detail, settings, rows);
  const switches = rows.filter((row) => row.on !== null);
  const banner = guildBannerUrl(guild);
  const number = (value: number | null) => value?.toLocaleString(locale) ?? "–";
  const link = (section: Section) => `/servers/${guild.id}/${section}`;

  return (
    <>
      <header
        className="hero"
        data-banner={banner ? true : undefined}
        style={banner ? { backgroundImage: `url("${banner}")` } : undefined}
      >
        <GuildIcon guild={guild} />
        <div className="hero-text">
          <h1>{guild.name}</h1>
          {bot && (
            <p className="bot-state" data-online={bot.online || undefined}>
              {!bot.online
                ? t("bot.state_offline")
                : bot.latency_ms === null
                  ? t("bot.state_online")
                  : t("bot.state_latency", { ms: bot.latency_ms })}
            </p>
          )}
        </div>
        <SyncButton onSync={sync} />
      </header>

      <dl className="stats">
        <div>
          <dt>{t("overview.members")}</dt>
          <dd>{number(guild.members)}</dd>
        </div>
        <div>
          <dt>{t("overview.online")}</dt>
          <dd>{number(guild.online)}</dd>
        </div>
        <div>
          <dt>{t("overview.active")}</dt>
          <dd>
            {switches.filter((row) => row.on).length}
            <small>/{switches.length}</small>
          </dd>
        </div>
      </dl>

      {issues.length > 0 ? (
        <section className="issues">
          <h2>{t("overview.attention")}</h2>
          <ul>
            {issues.map((issue) => (
              <li key={issue.key}>
                <TriangleAlert size={18} />
                <span>{issue.text}</span>
                <Link to={link(issue.section)}>{t("overview.review")}</Link>
              </li>
            ))}
          </ul>
        </section>
      ) : (
        <p className="all-good">
          <CircleCheck size={18} />
          {t("overview.ok")}
        </p>
      )}

      {groups.map((group) => (
        <section key={group.title} className="modules">
          <h2>{group.title}</h2>
          <ul>
            {group.rows.map(({ key, section, icon: Icon, name, detail: text, on }) => (
              <li key={key}>
                <Link to={link(section)}>
                  <Icon size={20} className="toggle-icon" data-on={on || undefined} />
                  <span className="module-text">
                    <strong>{name}</strong>
                    <small>{text}</small>
                  </span>
                  {on !== null && (
                    <span className="state" data-on={on || undefined}>
                      {t((on ? "overview.on" : "overview.off") as Key)}
                    </span>
                  )}
                  <ChevronRight size={18} className="module-arrow" />
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
