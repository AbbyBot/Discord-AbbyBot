import { useId, useRef, useState } from "react";

import { ApiError } from "../api";
import { useI18n } from "../i18n";
import { adminApi, type AdminServer, type Removal } from "./api";
import { fill, useCopy } from "./copy";

interface RemovalProps {
  server: AdminServer;
  block: boolean;
  onDone: (removal: Removal) => void;
}

/** The button that takes AbbyBot out of a server, for now or for good, and its confirmation. */
export function RemovalButton({ server, block, onDone }: RemovalProps) {
  const c = useCopy();
  const { errorText } = useI18n();
  const id = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const [reason, setReason] = useState("");
  const [announce, setAnnounce] = useState(true);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const inside = server.left_at === null;

  async function remove() {
    if (busy || !reason.trim()) return;
    setBusy(true);
    setProblem(null);
    try {
      const removal = await adminApi.remove(server.id, {
        block,
        reason,
        announce: inside && announce,
        message: inside && announce ? message : "",
      });
      dialog.current?.close();
      onDone(removal);
    } catch (error) {
      setProblem(error instanceof ApiError ? error.code : "unexpected");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" className="button danger" onClick={() => dialog.current?.showModal()}>
        {block ? c.block : c.remove}
      </button>
      <dialog
        ref={dialog}
        className="dialog"
        aria-labelledby={`${id}-title`}
        onCancel={(event) => busy && event.preventDefault()}
        onClose={() => setProblem(null)}
      >
        <h2 id={`${id}-title`}>
          {fill(block ? c.block_question : c.remove_question, { server: server.name })}
        </h2>
        <p>{block ? c.block_text : c.remove_text}</p>
        <div className="field">
          <label htmlFor={`${id}-reason`}>{c.reason}</label>
          <textarea
            id={`${id}-reason`}
            rows={2}
            required
            maxLength={500}
            value={reason}
            aria-describedby={`${id}-reason-hint`}
            onChange={(event) => setReason(event.target.value)}
          />
          <p id={`${id}-reason-hint`} className="hint">
            {c.reason_hint}
          </p>
        </div>
        {inside && (
          <label className="check">
            <input
              type="checkbox"
              checked={announce}
              onChange={(event) => setAnnounce(event.target.checked)}
            />
            {c.announce}
          </label>
        )}
        {inside && announce && (
          <div className="field">
            <label htmlFor={`${id}-message`}>{c.message}</label>
            <textarea
              id={`${id}-message`}
              rows={2}
              maxLength={300}
              value={message}
              aria-describedby={`${id}-message-hint`}
              onChange={(event) => setMessage(event.target.value)}
            />
            <p id={`${id}-message-hint`} className="hint">
              {c.message_hint}
            </p>
          </div>
        )}
        {problem && (
          <p className="problem" role="alert">
            {errorText(problem)}
          </p>
        )}
        <div className="actions">
          <button
            type="button"
            className="button quiet"
            disabled={busy}
            onClick={() => dialog.current?.close()}
          >
            {c.cancel}
          </button>
          <button
            type="button"
            className="button destructive"
            disabled={!reason.trim()}
            aria-disabled={busy}
            onClick={remove}
          >
            {busy ? c.working : block ? c.block : c.remove}
          </button>
        </div>
      </dialog>
    </>
  );
}
