import { Fragment, type ReactNode, useId, useRef } from "react";
import { flushSync } from "react-dom";

import { useMeta } from "../App";
import { type Key, useI18n } from "../i18n";

const PLACEHOLDERS = ["user_mention", "user_name", "server", "member_count"] as const;

/** The small part of Discord's Markdown people use in greetings: bold, italics, line breaks. */
function renderMarkdown(text: string): ReactNode {
  return text.split(/(\*\*.+?\*\*|\*.+?\*)/gs).map((part, index) => {
    if (/^\*\*.+\*\*$/s.test(part)) return <strong key={index}>{part.slice(2, -2)}</strong>;
    if (/^\*.+\*$/s.test(part)) return <em key={index}>{part.slice(1, -1)}</em>;
    return <Fragment key={index}>{part}</Fragment>;
  });
}

export function MessageEditor({
  value,
  fallback,
  embed,
  server,
  onChange,
}: {
  value: string | null;
  fallback: string;
  embed: boolean;
  server: string;
  onChange: (value: string | null) => void;
}) {
  const { t } = useI18n();
  const meta = useMeta();
  const id = useId();
  const input = useRef<HTMLTextAreaElement>(null);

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

  const sample: Record<string, string> = {
    user_mention: `@${t("preview.member")}`,
    user_name: t("preview.member"),
    server,
    member_count: "128",
  };
  const text = (value?.trim() ? value : fallback).replace(
    /\{(\w+)\}/g,
    (match, name: string) => sample[name] ?? match,
  );

  return (
    <>
      <div className="field">
        <label htmlFor={id}>{t("message.text")}</label>
        <textarea
          id={id}
          ref={input}
          rows={4}
          value={value ?? ""}
          placeholder={fallback}
          maxLength={meta.max_message_length}
          onChange={(event) => onChange(event.target.value || null)}
        />
        <div className="inserts">
          <span>{t("message.insert")}</span>
          {PLACEHOLDERS.map((name) => (
            <button key={name} type="button" onClick={() => insert(name)}>
              {t(`placeholder.${name}` as Key)}
            </button>
          ))}
        </div>
        <p className="hint">{t("message.default_hint")}</p>
      </div>
      <div className="field">
        <span className="label">{t("message.preview")}</span>
        <div className="preview">
          <img src="/abby.png" alt="" />
          <div>
            <strong>AbbyBot</strong>
            <div className={embed ? "preview-embed" : "preview-text"}>{renderMarkdown(text)}</div>
          </div>
        </div>
      </div>
    </>
  );
}
