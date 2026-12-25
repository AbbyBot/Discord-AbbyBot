import type { Locale } from "../api";
import { useI18n } from "../i18n";

export function LanguageSwitch() {
  const { locale, setLocale, t } = useI18n();
  return (
    <select
      className="compact"
      aria-label={t("nav.language")}
      value={locale}
      onChange={(event) => setLocale(event.target.value as Locale)}
    >
      <option value="en">English</option>
      <option value="es">Español</option>
    </select>
  );
}
