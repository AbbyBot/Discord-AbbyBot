import {
  Folder,
  Hash,
  type LucideIcon,
  Megaphone,
  MessagesSquare,
  Radio,
  TriangleAlert,
  Volume2,
} from "lucide-react";
import { type ReactNode, useId } from "react";

import type { Channel, Role } from "../api";
import { hex, roleIconUrl } from "../cdn";
import { useI18n } from "../i18n";
import { type Option, Picker } from "./Picker";

export function Toggle({
  label,
  hint,
  icon: Icon,
  checked,
  onChange,
}: {
  label: string;
  hint?: string;
  icon?: LucideIcon;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  const id = useId();
  return (
    <div className="toggle">
      {Icon && <Icon size={22} className="toggle-icon" data-on={checked || undefined} />}
      <div>
        <label htmlFor={id}>{label}</label>
        {hint && (
          <p id={`${id}-hint`} className="hint">
            {hint}
          </p>
        )}
      </div>
      <input
        id={id}
        type="checkbox"
        role="switch"
        checked={checked}
        aria-describedby={hint ? `${id}-hint` : undefined}
        onChange={(event) => onChange(event.target.checked)}
      />
    </div>
  );
}

export function Check({
  label,
  checked,
  onChange,
}: {
  label: ReactNode;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="check">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      {label}
    </label>
  );
}

// --- channels ---

const CATEGORY = 4;
const CHANNEL_ICONS: Record<number, LucideIcon> = {
  0: Hash,
  2: Volume2,
  4: Folder,
  5: Megaphone,
  13: Radio,
  15: MessagesSquare,
};

function ChannelIcon({ type }: { type: number }) {
  const Icon = CHANNEL_ICONS[type] ?? Hash;
  return <Icon size={18} className="option-icon" />;
}

const isVoice = (channel: Channel) => channel.type === 2 || channel.type === 13;

/** In Discord's order: loose channels, then each category; text channels before voice ones. */
function useChannelOptions(
  channels: Channel[],
  describe: (channel: Channel) => Partial<Option> | null,
): Option[] {
  const { t } = useI18n();
  const byPosition = (a: Channel, b: Channel) =>
    Number(isVoice(a)) - Number(isVoice(b)) || a.position - b.position;
  const categories = channels.filter((c) => c.type === CATEGORY).sort(byPosition);
  return [null, ...categories].flatMap((category) => {
    const children = channels
      .filter((c) => c.type !== CATEGORY && c.parent_id === (category?.id ?? null))
      .sort(byPosition);
    const group = category?.name ?? t("channel.uncategorized");
    return (category ? [category, ...children] : children).flatMap((channel) => {
      const extra = describe(channel);
      if (extra === null) return [];
      const icon = <ChannelIcon type={channel.type} />;
      return [{ id: channel.id, label: channel.name, icon, group, ...extra }];
    });
  });
}

function useGoneChannel() {
  const { t } = useI18n();
  return {
    label: t("channel.gone"),
    icon: <TriangleAlert size={18} className="option-icon warning" />,
  };
}

/** The channel a module posts in. */
export function ChannelPicker({
  channels,
  value,
  onChange,
}: {
  channels: Channel[];
  value: string | null;
  onChange: (id: string | null) => void;
}) {
  const { t } = useI18n();
  const missing = useGoneChannel();
  const options = useChannelOptions(channels, (channel) =>
    channel.postable ? { note: channel.writable ? undefined : t("picker.no_access") } : null,
  );
  const chosen = channels.find((channel) => channel.id === value);
  return (
    <div>
      <Picker
        label={t("message.channel")}
        options={options}
        value={value === null ? [] : [value]}
        placeholder={t("channel.choose")}
        searchLabel={t("picker.search_channels")}
        missing={missing}
        onChange={([id]) => onChange(id ?? null)}
      />
      {chosen && !chosen.writable && (
        <p className="problem">
          <TriangleAlert size={16} />
          {t("channel.not_writable")}
        </p>
      )}
    </div>
  );
}

/** Several channels or whole categories. */
export function IgnoredChannelsPicker({
  channels,
  value,
  onChange,
}: {
  channels: Channel[];
  value: string[];
  onChange: (ids: string[]) => void;
}) {
  const { t } = useI18n();
  const missing = useGoneChannel();
  const options = useChannelOptions(channels, (channel) =>
    channel.type === CATEGORY ? { note: t("picker.whole_category") } : {},
  );
  return (
    <Picker
      multiple
      label={t("logs.ignored")}
      options={options}
      value={value}
      placeholder={t("logs.ignored_add")}
      searchLabel={t("picker.search_channels")}
      missing={missing}
      onChange={onChange}
    />
  );
}

// --- roles ---

function RoleMark({ role }: { role: Role }) {
  const icon = roleIconUrl(role);
  if (icon) return <img className="role-icon" src={icon} alt="" />;
  if (role.emoji) return <span className="role-icon">{role.emoji}</span>;
  const colors = role.colors.map(hex);
  return (
    <span
      className="role-dot"
      style={{
        background:
          colors.length > 1 ? `linear-gradient(135deg, ${colors.join(", ")})` : colors[0],
      }}
    />
  );
}

export function RolesPicker({
  roles,
  value,
  max,
  onChange,
}: {
  roles: Role[];
  value: string[];
  max: number;
  onChange: (ids: string[]) => void;
}) {
  const { t } = useI18n();
  const full = value.length >= max;
  const options = [...roles]
    .sort((a, b) => Number(b.assignable) - Number(a.assignable) || b.position - a.position)
    .map((role) => ({
      id: role.id,
      label: role.name,
      icon: <RoleMark role={role} />,
      note: role.assignable ? undefined : t("autorole.above"),
      disabled: !role.assignable || full,
    }));
  return (
    <Picker
      multiple
      label={t("autorole.roles")}
      options={options}
      value={value}
      placeholder={t("autorole.add")}
      searchLabel={t("picker.search_roles")}
      onChange={onChange}
    />
  );
}
