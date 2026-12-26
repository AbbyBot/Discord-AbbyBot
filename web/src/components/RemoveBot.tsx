import { LogOut } from "lucide-react";
import { useId, useRef, useState } from "react";
import { useNavigate } from "react-router";

import { api, ApiError, type Guild } from "../api";
import { useI18n } from "../i18n";
import { useSession } from "../session";

/** What the list of servers needs to confirm it. */
export interface RemovedFrom {
  name: string;
  announced: boolean;
}

/** Takes AbbyBot out of the server, after asking for confirmation and an optional reason. */
export function RemoveBot({ guild }: { guild: Guild }) {
  const { t, errorText } = useI18n();
  const { guilds, meta, updateAccount } = useSession();
  const navigate = useNavigate();
  const id = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const [reason, setReason] = useState("");
  const [removing, setRemoving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function remove() {
    if (removing) return;
    setRemoving(true);
    setProblem(null);
    try {
      const { announced } = await api.leave(guild.id, reason);
      updateAccount({
        guilds: guilds.map((other) => (other.id === guild.id ? { ...other, has_bot: false } : other)),
      });
      const removed: RemovedFrom = { name: guild.name, announced };
      navigate("/servers", { state: { removed } });
    } catch (error) {
      setProblem(error instanceof ApiError ? error.code : "unexpected");
      setRemoving(false);
    }
  }

  return (
    <section className="panel">
      <div className="toggle remove-bot">
        <LogOut size={22} className="toggle-icon" />
        <div>
          <h2>{t("remove.title")}</h2>
          <p className="hint">{t("remove.hint")}</p>
        </div>
        <button type="button" className="button danger" onClick={() => dialog.current?.showModal()}>
          {t("remove.open")}
        </button>
      </div>
      <dialog
        ref={dialog}
        className="dialog"
        aria-labelledby={`${id}-title`}
        // Escape closes it, except while AbbyBot is leaving.
        onCancel={(event) => removing && event.preventDefault()}
        onClose={() => setProblem(null)}
      >
        <h2 id={`${id}-title`}>{t("remove.question", { server: guild.name })}</h2>
        <p>{t("remove.what_happens")}</p>
        <div className="field">
          <label htmlFor={id}>{t("remove.reason")}</label>
          <textarea
            id={id}
            rows={3}
            value={reason}
            maxLength={meta.max_reason_length}
            aria-describedby={`${id}-hint`}
            onChange={(event) => setReason(event.target.value)}
          />
          <p id={`${id}-hint`} className="hint">
            {t("remove.reason_hint")}
          </p>
        </div>
        {problem && (
          <p className="problem" role="alert">
            {errorText(problem)}
          </p>
        )}
        <div className="actions">
          <button
            type="button"
            className="button quiet"
            disabled={removing}
            onClick={() => dialog.current?.close()}
          >
            {t("remove.cancel")}
          </button>
          <button
            type="button"
            className="button destructive"
            aria-disabled={removing}
            onClick={remove}
          >
            {t(removing ? "remove.busy" : "remove.confirm")}
          </button>
        </div>
      </dialog>
    </section>
  );
}
