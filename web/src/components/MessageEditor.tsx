import { AtSign, Hash, type LucideIcon, Server, UserRound } from "lucide-react";
import { Fragment, type ReactNode, useId, useRef } from "react";
import { flushSync } from "react-dom";

import type { GuildDetail } from "../api";
import { avatarUrl, botAvatarUrl } from "../cdn";
import { type Key, useI18n } from "../i18n";
import { useSession } from "../session";
import { Avatar } from "./Avatar";

const PLACEHOLDERS: Record<string, LucideIcon> = {
  user_mention: AtSign,
  user_name: UserRound,
  server: Server,
  member_count: Hash,
};

/** The small part of Discord's Markdown people use in greetings: bold and italics. */
function renderMarkdown(text: string, values: Record<string, ReactNode>): ReactNode {
  return text.split(/(\*\*.+?\*\*|\*.+?\*)/gs).map((part, index) => {
    if (/^\*\*.+\*\*$/s.test(part)) {
      return <strong key={index}>{fill(part.slice(2, -2), values)}</strong>;
    }
    if (/^\*.+\*$/s.test(part)) return <em key={index}>{fill(part.slice(1, -1), values)}</em>;
    return <Fragment key={index}>{fill(part, values)}</Fragment>;
  });
}

function fill(text: string, values: Record<string, ReactNode>): ReactNode {
  return text
    .split(/(\{\w+\})/g)
    .map((part, index) => <Fragment key={index}>{values[part.slice(1, -1)] ?? part}</Fragment>);
}

export function MessageEditor({
  value,
  fallback,
  embed,
  mention = false,
  detail,
  onChange,
}: {
  value: string | null;
  fallback: string;
  embed: boolean;
  /** Whether the member is also pinged above the card (welcome messages). */
  mention?: boolean;
  detail: GuildDetail;
  onChange: (value: string | null) => void;
}) {
  const { t, locale } = useI18n();
  const { user, meta } = useSession();
  const id = useId();
  const input = useRef<HTMLTextAreaElement>(null);
  const length = value?.length ?? 0;

  function insert(name: string) {
    const token = `{${name}}`;
    const current = value ?? "";
    const start = input.current?.selectionStart ?? current.length;
    const end = input.current?.selectionEnd ?? start;
    const next = current.slice(0, start) + token + current.slice(end);
    if (next.length > meta.max_message_length) return;
    // Render first, so the cursor can be placed after the inserted text right away.
    flushSync(() => onChange(next));
    input.current?.focus();
    input.current?.setSelectionRange(start + token.length, start + token.length);
  }

  // The preview uses the signed-in user as the member who just joined.
  const pill = <span className="mention">@{user.name}</span>;
  const text = renderMarkdown(value?.trim() ? value : fallback, {
    user_mention: pill,
    user_name: user.name,
    server: detail.guild.name,
    member_count: detail.guild.members ?? 128,
  });
  const time = new Date().toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });

  return (
    <div className="message">
      <div className="field">
        <label htmlFor={id}>{t("message.text")}</label>
        <div className="editor">
          <textarea
            id={id}
            ref={input}
            rows={4}
            value={value ?? ""}
            placeholder={fallback}
            maxLength={meta.max_message_length}
            aria-describedby={`${id}-hint`}
            onChange={(event) => onChange(event.target.value || null)}
          />
          <div className="editor-tools" role="group" aria-label={t("message.insert")}>
            {Object.entries(PLACEHOLDERS).map(([name, Icon]) => (
              <button key={name} type="button" onClick={() => insert(name)}>
                <Icon size={14} />
                {t(`placeholder.${name}` as Key)}
              </button>
            ))}
            <span className="editor-count">
              {length}/{meta.max_message_length}
            </span>
          </div>
        </div>
        <p id={`${id}-hint`} className="hint">
          {t("message.default_hint")}
        </p>
      </div>
      <div className="field">
        <span className="label">{t("message.preview")}</span>
        <div className="preview">
          <Avatar
            src={botAvatarUrl(detail.bot, detail.guild.id)}
            decoration={detail.bot.decoration}
            size={40}
          />
          <div>
            <p className="preview-author">
              <strong>{detail.bot.name}</strong>
              <span className="app-badge">{t("preview.app")}</span>
              <small>{t("preview.today", { time })}</small>
            </p>
            {embed ? (
              <>
                {mention && <p>{pill}</p>}
                <div className="preview-embed">
                  <div className="preview-text">{text}</div>
                  <img src={avatarUrl(user)} alt="" />
                </div>
              </>
            ) : (
              <div className="preview-text">{text}</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
