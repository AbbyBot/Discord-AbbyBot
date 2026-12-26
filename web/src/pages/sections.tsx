import {
  Gavel,
  Languages,
  type LucideIcon,
  Mail,
  MessageSquare,
  MessageSquareText,
  Server,
  Sparkles,
  Tags,
  TriangleAlert,
  UsersRound,
  Volume2,
} from "lucide-react";
import type { ReactNode } from "react";

import type { GuildDetail, Locale, LogCategory, Modules, Settings, TestKind } from "../api";
import {
  ChannelPicker,
  Check,
  IgnoredChannelsPicker,
  RolesPicker,
  Toggle,
} from "../components/fields";
import { MessageEditor } from "../components/MessageEditor";
import { Picker } from "../components/Picker";
import { RemoveBot } from "../components/RemoveBot";
import { TestButton } from "../components/TestButton";
import { type Key, useI18n } from "../i18n";
import { useSession } from "../session";

export interface SectionProps {
  detail: GuildDetail;
  /** Ask Discord again for `detail`. */
  sync: () => Promise<void>;
  /** Have AbbyBot send a test message with the settings in the editor. */
  test: (kind: TestKind) => Promise<void>;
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
  return (
    <p className="notice">
      <TriangleAlert size={20} />
      {t(`missing.${name}` as Key)}
    </p>
  );
}

/** A switch whose details only show while it is on. */
function Panel({
  label,
  hint,
  icon,
  enabled,
  onToggle,
  children,
}: {
  label: string;
  hint?: string;
  icon: LucideIcon;
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
  children: ReactNode;
}) {
  return (
    <section className="panel">
      <Toggle label={label} hint={hint} icon={icon} checked={enabled} onChange={onToggle} />
      {enabled && <div className="panel-body">{children}</div>}
    </section>
  );
}

export function GeneralSection({ detail, settings, update }: SectionProps) {
  const { t } = useI18n();
  const { meta } = useSession();
  return (
    <>
      <Heading name="general" />
      <section className="panel">
        <div className="toggle">
          <Languages size={22} className="toggle-icon" data-on />
          <div>
            <Picker
              label={t("general.locale")}
              options={Object.entries(meta.locales).map(([id, label]) => ({ id, label }))}
              value={[settings.locale]}
              placeholder=""
              onChange={([id]) => update({ locale: id as Locale })}
            />
            <p className="hint">{t("general.locale_hint")}</p>
          </div>
        </div>
      </section>
      <section className="panel">
        <Toggle
          icon={Sparkles}
          label={t("general.reactions")}
          hint={t("general.reactions_hint")}
          checked={settings.events_enabled}
          onChange={(events_enabled) => update({ events_enabled })}
        />
      </section>
      <RemoveBot guild={detail.guild} />
    </>
  );
}

function ChannelMessage({
  name,
  detail,
  settings,
  updateModule,
  test,
}: SectionProps & { name: "welcome" | "goodbye" }) {
  const { t } = useI18n();
  const { meta } = useSession();
  const config = settings.modules[name];
  return (
    <Panel
      icon={MessageSquareText}
      label={t("welcome.channel_message")}
      enabled={config.enabled}
      onToggle={(enabled) => updateModule(name, { enabled })}
    >
      <ChannelPicker
        channels={detail.channels}
        value={config.channel_id}
        onChange={(channel_id) => updateModule(name, { channel_id })}
      />
      <MessageEditor
        value={config.message}
        fallback={meta.default_messages[settings.locale][name]}
        embed={config.embed}
        mention={name === "welcome"}
        detail={detail}
        onChange={(message) => updateModule(name, { message })}
      />
      <Check
        label={t("message.embed")}
        checked={config.embed}
        onChange={(embed) => updateModule(name, { embed })}
      />
      <TestButton onTest={() => test(name)} />
    </Panel>
  );
}

export function WelcomeSection(props: SectionProps) {
  const { t } = useI18n();
  const { meta } = useSession();
  const { detail, settings, updateModule, test } = props;
  const config = settings.modules.welcome;
  return (
    <>
      <Heading name="welcome" />
      <ChannelMessage {...props} name="welcome" />
      <Panel
        icon={Mail}
        label={t("welcome.dm")}
        hint={t("welcome.dm_hint")}
        enabled={config.dm_enabled}
        onToggle={(dm_enabled) => updateModule("welcome", { dm_enabled })}
      >
        <MessageEditor
          value={config.dm_message}
          fallback={meta.default_messages[settings.locale].dm}
          embed={false}
          detail={detail}
          onChange={(dm_message) => updateModule("welcome", { dm_message })}
        />
        <TestButton onTest={() => test("welcome_dm")} />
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
  const { meta } = useSession();
  const config = settings.modules.autorole;
  // Roles deleted in Discord are dropped on the next change.
  const chosen = config.role_ids.filter((id) => detail.roles.some((role) => role.id === id));
  return (
    <>
      <Heading name="autorole" />
      <MissingPermission detail={detail} name="manage_roles" />
      <Panel
        icon={Tags}
        label={t("autorole.enable")}
        hint={t("autorole.enable_hint")}
        enabled={config.enabled}
        onToggle={(enabled) => updateModule("autorole", { enabled, role_ids: chosen })}
      >
        <div>
          <RolesPicker
            roles={detail.roles}
            value={chosen}
            max={meta.max_autoroles}
            onChange={(role_ids) => updateModule("autorole", { role_ids })}
          />
          <p className="hint">
            {t(detail.roles.length ? "autorole.limit" : "autorole.none", {
              max: meta.max_autoroles,
            })}{" "}
            {detail.roles.some((role) => !role.assignable) && t("autorole.disabled_hint")}
          </p>
        </div>
      </Panel>
    </>
  );
}

export const LOG_ICONS: Record<LogCategory, LucideIcon> = {
  moderation: Gavel,
  members: UsersRound,
  messages: MessageSquare,
  server: Server,
  voice: Volume2,
};

function LogPanel({
  category,
  events,
  detail,
  settings,
  updateModule,
  test,
}: SectionProps & { category: LogCategory; events: string[] }) {
  const { t } = useI18n();
  const name = `log_${category}` as const;
  const config = settings.modules[name];
  const chosen = config.events ?? events;
  return (
    <Panel
      icon={LOG_ICONS[category]}
      label={t(`logs.${category}`)}
      hint={t(`logs.${category}_hint`)}
      enabled={config.enabled}
      onToggle={(enabled) => updateModule(name, { enabled })}
    >
      <ChannelPicker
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
        <IgnoredChannelsPicker
          channels={detail.channels}
          value={config.ignored_channel_ids}
          onChange={(ignored_channel_ids) => updateModule(name, { ignored_channel_ids })}
        />
      )}
      <TestButton onTest={() => test(name)} />
    </Panel>
  );
}

export function LogsSection(props: SectionProps) {
  const { meta } = useSession();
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
