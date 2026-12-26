import { Cake, ShieldCheck } from "lucide-react";
import { useRef, useState } from "react";
import { Navigate } from "react-router";

import { type AccountSettings, api, ApiError, type Birthday } from "../api";
import { ErrorNotice } from "../components/feedback";
import { Picker } from "../components/Picker";
import { ProfileHeader, ProfileNames } from "../components/ProfileHeader";
import { Shell } from "../components/Shell";
import { RowsSkeleton } from "../components/Skeleton";
import { useI18n } from "../i18n";
import { useSession } from "../session";
import { useLoad } from "../useLoad";

const LEAP_YEAR = 2000; // birthdays have no year, and February 29 exists
const daysIn = (month: number) => new Date(LEAP_YEAR, month, 0).getDate();

/** Runs one change at a time and keeps what went wrong or well. */
function useChange(onDone: (settings: AccountSettings) => void) {
  const { errorText } = useI18n();
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ text: string; failed: boolean } | null>(null);
  async function run(change: () => Promise<AccountSettings>, done: string): Promise<void> {
    if (busy) return;
    setBusy(true);
    setResult(null);
    try {
      onDone(await change());
      setResult({ text: done, failed: false });
    } catch (error) {
      const code = error instanceof ApiError ? error.code : "unexpected";
      setResult({ text: errorText(code), failed: true });
    }
    setBusy(false);
  }
  const status = (
    <span className="result" role="status" data-failed={result?.failed || undefined}>
      {result?.text}
    </span>
  );
  return { busy, run, status, clear: () => setResult(null) };
}

interface PanelProps {
  settings: AccountSettings;
  onChange: (settings: AccountSettings) => void;
}

function BirthdayPanel({ settings, onChange }: PanelProps) {
  const { t, locale } = useI18n();
  const saved = settings.birthday;
  const [draft, setDraft] = useState<Partial<Birthday>>(saved ?? {});
  const { busy, run, status, clear } = useChange((next) => {
    onChange(next);
    setDraft(next.birthday ?? {});
  });
  const { day, month } = draft;
  const monthName = (index: number) =>
    new Date(LEAP_YEAR, index, 1).toLocaleString(locale, { month: "long" });
  const complete = day !== undefined && month !== undefined;
  const changed = day !== saved?.day || month !== saved?.month;
  const edit = (change: Partial<Birthday>) => {
    clear();
    setDraft((current) => {
      const next = { ...current, ...change };
      // From the 31st to a shorter month: its last day.
      if (next.day && next.month) next.day = Math.min(next.day, daysIn(next.month));
      return next;
    });
  };
  return (
    <section className="panel">
      <div className="toggle">
        <Cake size={22} className="toggle-icon" data-on={saved !== null || undefined} />
        <div>
          <h2>{t("profile.birthday")}</h2>
          <p className="hint">{t("profile.birthday_hint")}</p>
        </div>
      </div>
      <div className="panel-body">
        <div className="date-fields">
          <Picker
            label={t("profile.day")}
            options={Array.from({ length: month ? daysIn(month) : 31 }, (_, index) => ({
              id: String(index + 1),
              label: String(index + 1),
            }))}
            value={day === undefined ? [] : [String(day)]}
            placeholder="–"
            onChange={([id]) => edit({ day: Number(id) })}
          />
          <Picker
            label={t("profile.month")}
            options={Array.from({ length: 12 }, (_, index) => ({
              id: String(index + 1),
              label: monthName(index),
            }))}
            value={month === undefined ? [] : [String(month)]}
            placeholder="–"
            onChange={([id]) => edit({ month: Number(id) })}
          />
        </div>
        <div className="actions">
          <button
            type="button"
            className="button primary"
            disabled={!complete || !changed || busy}
            onClick={() =>
              complete && run(() => api.setBirthday({ day, month }), t("profile.saved"))
            }
          >
            {t("profile.save")}
          </button>
          {saved && (
            <button
              type="button"
              className="button danger"
              disabled={busy}
              onClick={() => run(() => api.setBirthday(null), t("profile.birthday_removed"))}
            >
              {t("profile.remove")}
            </button>
          )}
          {status}
        </div>
      </div>
    </section>
  );
}

function ParticipationPanel({ settings, onChange }: PanelProps) {
  const { t } = useI18n();
  const dialog = useRef<HTMLDialogElement>(null);
  const { busy, run, status } = useChange(onChange);
  const { participates } = settings;
  return (
    <section className="panel">
      <div className="toggle">
        <ShieldCheck size={22} className="toggle-icon" data-on={participates || undefined} />
        <div>
          <h2>{t("profile.privacy")}</h2>
          <p className="hint">{t(participates ? "profile.taking_part" : "profile.left_out")}</p>
          {status}
        </div>
        <button
          type="button"
          className={participates ? "button danger" : "button"}
          disabled={busy}
          onClick={() =>
            participates
              ? dialog.current?.showModal()
              : run(() => api.setParticipation(true), t("profile.joined"))
          }
        >
          {t(participates ? "profile.leave" : "profile.join")}
        </button>
      </div>
      <dialog ref={dialog} className="dialog" aria-labelledby="leave-title">
        <h2 id="leave-title">{t("profile.leave_question")}</h2>
        <p>{t("profile.leave_text")}</p>
        <p className="muted">{t("profile.leave_exception")}</p>
        <div className="actions">
          <button
            type="button"
            className="button quiet"
            onClick={() => dialog.current?.close()}
          >
            {t("remove.cancel")}
          </button>
          <button
            type="button"
            className="button destructive"
            onClick={() => {
              dialog.current?.close();
              void run(() => api.setParticipation(false), t("profile.erased"));
            }}
          >
            {t("profile.leave_confirm")}
          </button>
        </div>
      </dialog>
    </section>
  );
}

export function ProfilePage() {
  const { t } = useI18n();
  const { user } = useSession();
  const { data, error, reload } = useLoad(api.accountSettings);
  const [changed, setChanged] = useState<AccountSettings | null>(null);
  const settings = changed ?? data;
  if (error?.status === 401) return <Navigate to="/login?error=login_required" replace />;
  return (
    <Shell>
      <div className="profile-page">
        <header className="section-heading">
          <h1>{t("profile.title")}</h1>
          <p className="muted">{t("profile.text")}</p>
        </header>
        <section className="profile-card">
          <ProfileHeader user={user} />
          <div className="profile-body">
            <ProfileNames user={user} />
          </div>
        </section>
        {error ? (
          <ErrorNotice code={error.code} onRetry={reload} />
        ) : !settings ? (
          <RowsSkeleton />
        ) : (
          <>
            {settings.participates && <BirthdayPanel settings={settings} onChange={setChanged} />}
            <ParticipationPanel settings={settings} onChange={setChanged} />
          </>
        )}
      </div>
    </Shell>
  );
}
