import { type ReactNode, useId } from "react";

import type { Channel } from "../api";
import { useI18n } from "../i18n";

const CATEGORY = 4;

export function Toggle({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string;
  hint?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  const id = useId();
  return (
    <div className="toggle">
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
  disabled,
  title,
  onChange,
}: {
  label: ReactNode;
  checked: boolean;
  disabled?: boolean;
  title?: string;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="check" title={title} data-disabled={disabled || undefined}>
      <input
        type="checkbox"
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
      />
      {label}
    </label>
  );
}

/** Channels grouped under their category, in the order Discord shows them. */
function grouped(channels: Channel[]): { category: Channel | null; children: Channel[] }[] {
  const byPosition = (a: Channel, b: Channel) => a.position - b.position;
  const categories = channels.filter((c) => c.type === CATEGORY).sort(byPosition);
  const rest = channels.filter((c) => c.type !== CATEGORY).sort(byPosition);
  return [null, ...categories]
    .map((category) => ({
      category,
      children: rest.filter((c) => c.parent_id === (category?.id ?? null)),
    }))
    .filter((group) => group.children.length > 0);
}

export function ChannelSelect({
  channels,
  value,
  onChange,
}: {
  channels: Channel[];
  value: string | null;
  onChange: (id: string | null) => void;
}) {
  const { t } = useI18n();
  const id = useId();
  const postable = channels.filter((c) => c.postable || c.type === CATEGORY);
  const chosen = channels.find((c) => c.id === value);
  const problem =
    value === null ? null : !chosen ? null : chosen.writable ? null : t("channel.not_writable");
  return (
    <div className="field">
      <label htmlFor={id}>{t("message.channel")}</label>
      <select id={id} value={value ?? ""} onChange={(e) => onChange(e.target.value || null)}>
        <option value="">{t("channel.choose")}</option>
        {value !== null && !chosen && <option value={value}>{t("channel.gone")}</option>}
        {grouped(postable).map(({ category, children }) => (
          <optgroup key={category?.id ?? "none"} label={category?.name ?? t("channel.uncategorized")}>
            {children.map((channel) => (
              <option key={channel.id} value={channel.id}>
                # {channel.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      {problem && <p className="problem">{problem}</p>}
    </div>
  );
}

/** Pick several channels or whole categories, shown as removable chips. */
export function ChannelList({
  label,
  channels,
  value,
  onChange,
}: {
  label: string;
  channels: Channel[];
  value: string[];
  onChange: (ids: string[]) => void;
}) {
  const { t } = useI18n();
  const id = useId();
  const nameOf = (channelId: string) =>
    channels.find((c) => c.id === channelId)?.name ?? t("channel.gone");
  const free = (channel: Channel) => !value.includes(channel.id);
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {value.length > 0 && (
        <ul className="chips">
          {value.map((channelId) => (
            <li key={channelId}>
              {nameOf(channelId)}
              <button
                type="button"
                aria-label={t("common.remove", { name: nameOf(channelId) })}
                onClick={() => onChange(value.filter((other) => other !== channelId))}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <select id={id} value="" onChange={(e) => onChange([...value, e.target.value])}>
        <option value="">{t("logs.ignored_add")}</option>
        {grouped(channels).map(({ category, children }) => (
          <optgroup key={category?.id ?? "none"} label={category?.name ?? t("channel.uncategorized")}>
            {category && free(category) && <option value={category.id}>{category.name} (*)</option>}
            {children.filter(free).map((channel) => (
              <option key={channel.id} value={channel.id}>
                # {channel.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </div>
  );
}
