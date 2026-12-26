import { Send } from "lucide-react";
import { useEffect, useState } from "react";

import { ApiError } from "../api";
import { useI18n } from "../i18n";

/** Has AbbyBot send the message for real, with the values in the editor (saved or not). */
export function TestButton({ onTest }: { onTest: () => Promise<void> }) {
  const { t, errorText } = useI18n();
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState<{ text: string; failed: boolean } | null>(null);

  useEffect(() => {
    if (!result || result.failed) return;
    const timer = setTimeout(() => setResult(null), 5000);
    return () => clearTimeout(timer);
  }, [result]);

  async function send() {
    if (sending) return;
    setSending(true);
    setResult(null);
    try {
      await onTest();
      setResult({ text: t("test.sent"), failed: false });
    } catch (error) {
      setResult({
        text: errorText(error instanceof ApiError ? error.code : "unexpected"),
        failed: true,
      });
    }
    setSending(false);
  }

  return (
    <div className="test">
      <button type="button" className="button" aria-disabled={sending} onClick={send}>
        <Send size={16} />
        {t(sending ? "test.sending" : "test.button")}
      </button>
      <span role="status" data-failed={result?.failed || undefined}>
        {result?.text}
      </span>
    </div>
  );
}
