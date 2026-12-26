import { Send } from "lucide-react";
import { useState } from "react";

import { ErrorNotice } from "../components/feedback";
import { RowsSkeleton } from "../components/Skeleton";
import { useI18n } from "../i18n";
import { relativeTime } from "../time";
import { adminApi, type AdminJobs } from "./api";
import { fill, useCopy } from "./copy";
import { useAdminLoad } from "./useAdminLoad";

function Images({ images }: { images: AdminJobs["images"] }) {
  const c = useCopy();
  const { locale } = useI18n();
  const number = (value: number) => value.toLocaleString(locale);
  const failures = Object.entries(images.failed);

  return (
    <>
      <h2>{c.images}</h2>
      <dl className="stats">
        <div>
          <dt>{c.waiting}</dt>
          <dd>{number(images.waiting + images.running)}</dd>
        </div>
        <div>
          <dt>{c.done}</dt>
          <dd>{number(images.done)}</dd>
        </div>
        <div>
          <dt>{c.not_done}</dt>
          <dd>{number(failures.reduce((sum, [, count]) => sum + count, 0))}</dd>
        </div>
      </dl>
      {images.seconds !== null && (
        <p className="hint">
          {fill(c.seconds, {
            seconds: images.seconds.toLocaleString(locale, { maximumFractionDigits: 1 }),
          })}
        </p>
      )}
      {failures.map(([reason, count]) => (
        <p key={reason} className="hint">
          {number(count)}: {c.failure[reason] ?? reason}
        </p>
      ))}
    </>
  );
}

function Alerts({ enabled }: { enabled: boolean }) {
  const c = useCopy();
  const [state, setState] = useState<"idle" | "busy" | "sent" | "failed">("idle");

  async function test() {
    setState("busy");
    try {
      await adminApi.testAlerts();
      setState("sent");
    } catch {
      setState("failed");
    }
  }

  return (
    <section className="panel stack">
      <h2>{c.alerts}</h2>
      <p>{enabled ? c.alerts_on : c.alerts_off}</p>
      {enabled && (
        <button type="button" className="button" disabled={state === "busy"} onClick={test}>
          <Send size={18} />
          {c.send_test}
        </button>
      )}
      <div role="status">
        {state === "sent" && <p className="notice done">{c.test_sent}</p>}
        {state === "failed" && <p className="notice">{c.test_failed}</p>}
      </div>
    </section>
  );
}

export function JobsPage({ onLocked }: { onLocked: () => void }) {
  const c = useCopy();
  const { locale } = useI18n();
  const { data, error, reload } = useAdminLoad(adminApi.jobs, onLocked);
  const cleanup = data?.cleanup;

  return (
    <>
      <header className="section-heading">
        <h1>{c.jobs}</h1>
        <p className="muted">{c.jobs_text}</p>
      </header>
      {error ? (
        <ErrorNotice code={error.code} onRetry={reload} />
      ) : !data ? (
        <RowsSkeleton />
      ) : (
        <div className="admin-jobs">
          <section>
            <Images images={data.images} />
          </section>
          <section className="panel stack">
            <h2>{c.cleanup}</h2>
            <p>
              {cleanup
                ? fill(c.cleanup_text, {
                    when: relativeTime(cleanup.at, locale).replace(/^./, (x) => x.toUpperCase()),
                    guilds: cleanup.guilds.toLocaleString(locale),
                    users: cleanup.users.toLocaleString(locale),
                    images: cleanup.image_jobs.toLocaleString(locale),
                  })
                : c.no_cleanup}
            </p>
          </section>
          <Alerts enabled={data.alerts} />
        </div>
      )}
    </>
  );
}
