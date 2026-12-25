import { useI18n } from "../i18n";

export function Loading() {
  const { t } = useI18n();
  return (
    <p className="muted" role="status">
      {t("common.loading")}
    </p>
  );
}

export function ErrorNotice({ code, onRetry }: { code: string; onRetry?: () => void }) {
  const { t, errorText } = useI18n();
  return (
    <div className="stack" role="alert">
      <p>{errorText(code)}</p>
      {onRetry && (
        <button type="button" className="button" onClick={onRetry}>
          {t("common.retry")}
        </button>
      )}
    </div>
  );
}
