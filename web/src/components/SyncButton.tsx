import { RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";

import { ApiError } from "../api";
import { useI18n } from "../i18n";
import { useSession } from "../session";

/** Asks Discord again. Between uses there is a wait, shared by every sync button. */
export function SyncButton({ onSync }: { onSync: () => Promise<void> }) {
  const { t, errorText } = useI18n();
  const { meta, syncReadyAt, setSyncReadyAt } = useSession();
  const [syncing, setSyncing] = useState(false);
  const [message, setMessage] = useState<{ text: string; failed: boolean } | null>(null);
  const [now, setNow] = useState(Date.now);
  const wait = Math.max(0, Math.ceil((syncReadyAt - now) / 1000));

  useEffect(() => {
    if (syncReadyAt <= Date.now()) return;
    setNow(Date.now());
    const timer = setInterval(() => {
      setNow(Date.now());
      if (Date.now() >= syncReadyAt) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [syncReadyAt]);

  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => setMessage(null), message.failed ? 8000 : 3000);
    return () => clearTimeout(timer);
  }, [message]);

  async function sync() {
    if (syncing || wait > 0) return;
    setSyncing(true);
    setMessage(null);
    let seconds = meta.sync_cooldown;
    try {
      await onSync();
      setMessage({ text: t("sync.done"), failed: false });
    } catch (error) {
      const known = error instanceof ApiError ? error : new ApiError(0, "unexpected");
      seconds = known.retryAfter ?? (known.code === "network" ? 0 : seconds);
      setMessage({ text: errorText(known.code), failed: true });
    }
    setSyncReadyAt(Date.now() + seconds * 1000);
    setSyncing(false);
  }

  return (
    <div className="sync">
      <button
        type="button"
        className="button"
        // Not `disabled`: that would drop the keyboard focus in the middle of a sync.
        aria-disabled={syncing || wait > 0}
        data-syncing={syncing || undefined}
        title={t("sync.hint")}
        onClick={sync}
      >
        <RefreshCw size={18} />
        {syncing ? t("sync.busy") : wait > 0 ? t("sync.wait", { seconds: wait }) : t("sync.button")}
      </button>
      <span role="status" data-failed={message?.failed || undefined}>
        {message?.text}
      </span>
    </div>
  );
}
