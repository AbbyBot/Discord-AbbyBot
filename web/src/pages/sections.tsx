import { type ReactNode, useId } from "react";

import { useMeta } from "../App";
import type { GuildDetail, Locale, LogCategory, Modules, Settings } from "../api";
import { ChannelList, ChannelSelect, Check, Toggle } from "../components/fields";
import { MessageEditor } from "../components/MessageEditor";
import { type Key, useI18n } from "../i18n";

export interface SectionProps {
  detail: GuildDetail;
  settings: Settings;
  update: (change: Partial<Omit<Settings, "modules">>) => void;
  updateModule: <K extends keyof Modules>(name: K, change: Partial<Modules[K]>) => void;
}

function Heading({ name }: { name: "general" | "welcome" | "goodbye" | "autorole" | "logs" }) {
  const { t } = useI18n();
  return (
    <header className="section-heading">
      <h1>{t(`section.${name}`)}</h1>
      <p className="muted">{t(`${name}.text`)}</p>
    </header>
  );
}

function MissingPermission({ detail, name }: { detail: GuildDetail; name: string }) {
  const { t } = useI18n();
  if (!detail.missing_permissions.includes(name)) return null;
  return <p className="notice">{t(`missing.${name}` as Key)}</p>;
}

/** A switch whose details only show while it is on. */
function Panel({
  label,
  hint,
  enabled,
  onToggle,
  children,
}: {
  label: string;
  hint?: string;
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
  children: ReactNode;
}) {
  return (
    <section className="panel">
      <Toggle label={label} hint={hint} checked={enabled} onChange={onToggle} />
      {enabled && <div className="panel-body">{children}</div>}
    </section>
  );
}

export function GeneralSection({ settings, update }: SectionProps) {
  const { t } = useI18n();
  const meta = useMeta();
  const id = useId();
  return (
    <>
      <Heading name="general" />
      <section className="panel">
        <div className="field">
          <label htmlFor={id}>{t("general.locale")}</label>
          <select
            id={id}
            value={settings.locale}
            onChange={(event) => update({ locale: event.target.value as Locale })}
          >
            {Object.entries(meta.locales).map(([code, name]) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
          <p className="hint">{t("general.locale_hint")}</p>
        </div>
      </section>
      <section className="panel">
        <Toggle
          label={t("general.reactions")}
          hint={t("general.reactions_hint")}
          checked={settings.events_enabled}
          onChange={(events_enabled) => update({ events_enabled })}
        />
      </section>
    </>
  );
}

function ChannelMessage({
  name,
  detail,
  settings,
  updateModule,
}: SectionProps & { name: "welcome" | "goodbye" }) {
  const { t } = useI18n();
  const meta = useMeta();
  const config = settings.modules[name];
  return (
    <Panel
      label={t("welcome.channel_message")}
      enabled={config.enabled}
      onToggle={(enabled) => updateModule(name, { enabled })}
    >
      <ChannelSelect
        channels={detail.channels}
        value={config.channel_id}
        onChange={(channel_id) => updateModule(name, { channel_id })}
      />
      <MessageEditor
        value={config.message}
        fallback={meta.default_messages[settings.locale][name]}
        embed={config.embed}
        server={detail.guild.name}
        onChange={(message) => updateModule(name, { message })}
      />
      <Check
        label={t("message.embed")}
        checked={config.embed}
        onChange={(embed) => updateModule(name, { embed })}
      />
    </Panel>
  );
}

export function WelcomeSection(props: SectionProps) {
  const { t } = useI18n();
  const meta = useMeta();
  const { detail, settings, updateModule } = props;
  const config = settings.modules.welcome;
  return (
    <>
      <Heading name="welcome" />
      <ChannelMessage {...props} name="welcome" />
      <Panel
        label={t("welcome.dm")}
        hint={t("welcome.dm_hint")}
        enabled={config.dm_enabled}
        onToggle={(dm_enabled) => updateModule("welcome", { dm_enabled })}
      >
        <MessageEditor
          value={config.dm_message}
          fallback={meta.default_messages[settings.locale].dm}
          embed={false}
          server={detail.guild.name}
          onChange={(dm_message) => updateModule("welcome", { dm_message })}
        />
      </Panel>
    </>
  );
}

export function GoodbyeSection(props: SectionProps) {
  return (
    <>
      <Heading name="goodbye" />
      <ChannelMessage {...props} name="goodbye" />
    </>
  );
}

export function AutoroleSection({ detail, settings, updateModule }: SectionProps) {
  const { t } = useI18n();
  const meta = useMeta();
  const config = settings.modules.autorole;
  // Roles deleted in Discord are dropped on the next change.
  const chosen = config.role_ids.filter((id) => detail.roles.some((role) => role.id === id));
  const full = chosen.length >= meta.max_autoroles;
  return (
    <>
      <Heading name="autorole" />
      <MissingPermission detail={detail} name="manage_roles" />
      <Panel
        label={t("autorole.enable")}
        hint={t("autorole.enable_hint")}
        enabled={config.enabled}
        onToggle={(enabled) => updateModule("autorole", { enabled, role_ids: chosen })}
      >
        <div className="field" role="group" aria-label={t("autorole.roles")}>
          <span className="label">{t("autorole.roles")}</span>
          <div className="options">
            {detail.roles.map((role) => {
              const checked = chosen.includes(role.id);
              const blocked = !role.assignable;
              return (
                <Check
                  key={role.id}
                  checked={checked}
                  // A chosen role that stopped being assignable can still be removed.
                  disabled={!checked && (blocked || full)}
                  title={blocked ? t("autorole.blocked") : undefined}
                  label={
                    <>
                      <span
                        className="role-dot"
                        style={
                          role.color
                            ? { background: `#${role.color.toString(16).padStart(6, "0")}` }
                            : undefined
                        }
                      />
                      {role.name}
                    </>
                  }
                  onChange={(on) =>
                    updateModule("autorole", {
                      role_ids: on ? [...chosen, role.id] : chosen.filter((id) => id !== role.id),
                    })
                  }
                />
              );
            })}
          </div>
          <p className="hint">
            {detail.roles.length ? t("autorole.limit", { max: meta.max_autoroles }) : t("autorole.none")}
            {detail.roles.some((role) => !role.assignable) && ` ${t("autorole.disabled_hint")}`}
          </p>
        </div>
      </Panel>
    </>
  );
}

function LogPanel({
  category,
  events,
  detail,
  settings,
  updateModule,
}: SectionProps & { category: LogCategory; events: string[] }) {
  const { t } = useI18n();
  const name = `log_${category}` as const;
  const config = settings.modules[name];
  const chosen = config.events ?? events;
  return (
    <Panel
      label={t(`logs.${category}`)}
      hint={t(`logs.${category}_hint`)}
      enabled={config.enabled}
      onToggle={(enabled) => updateModule(name, { enabled })}
    >
      <ChannelSelect
        channels={detail.channels}
        value={config.channel_id}
        onChange={(channel_id) => updateModule(name, { channel_id })}
      />
      <div className="options">
        {events.map((event) => (
          <Check
            key={event}
            label={t(`event.${event}` as Key)}
            checked={chosen.includes(event)}
            onChange={(on) => {
              const next = events.filter((e) => (e === event ? on : chosen.includes(e)));
              updateModule(name, { events: next.length === events.length ? null : next });
            }}
          />
        ))}
      </div>
      {(category === "messages" || category === "voice") && (
        <ChannelList
          label={t("logs.ignored")}
          channels={detail.channels}
          value={config.ignored_channel_ids}
          onChange={(ignored_channel_ids) => updateModule(name, { ignored_channel_ids })}
        />
      )}
    </Panel>
  );
}

export function LogsSection(props: SectionProps) {
  const meta = useMeta();
  return (
    <>
      <Heading name="logs" />
      <MissingPermission detail={props.detail} name="view_audit_log" />
      {meta.log_categories.map(({ id, events }) => (
        <LogPanel key={id} {...props} category={id} events={events} />
      ))}
    </>
  );
}
