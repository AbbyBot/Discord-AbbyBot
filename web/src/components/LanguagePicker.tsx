import type { Locale } from "../api";
import { useI18n } from "../i18n";
import { Picker } from "./Picker";

const LANGUAGES = [
  { id: "en", label: "English" },
  { id: "es", label: "Español" },
];

/** Language of the panel itself (not the one AbbyBot speaks in a server). */
export function LanguagePicker({ hideLabel }: { hideLabel?: boolean }) {
  const { locale, setLocale, t } = useI18n();
  return (
    <Picker
      label={t("nav.panel_language")}
      hideLabel={hideLabel}
      options={LANGUAGES}
      value={[locale]}
      placeholder=""
      onChange={([id]) => setLocale(id as Locale)}
    />
  );
}
