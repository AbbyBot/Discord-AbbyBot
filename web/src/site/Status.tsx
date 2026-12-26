import { useI18n } from "../i18n";
import { useCopy, usePublicStatus } from "./hooks";
import { Module, PageHead } from "./parts";

export function StatusPage() {
  const { locale } = useI18n();
  const { status: c, nav } = useCopy();
  const status = usePublicStatus();
  const known = typeof status === "object" ? status : null;
  const answer = known ? (known.online ? c.online : c.offline) : status === "loading" ? c.checking : c.unknown;
  const emote = known ? (known.online ? "heart" : "tired") : "think";
  const figures: [string, string][] = known
    ? [
        ...(known.latency_ms === null
          ? []
          : [[c.latency, `${known.latency_ms.toLocaleString(locale)} ms`] as [string, string]]),
        [c.servers, known.servers.toLocaleString(locale)],
        [c.members, known.members.toLocaleString(locale)],
      ]
    : [];
  return (
    <>
      <PageHead title={c.title} text={c.text} />
      <Module title={nav.status}>
        <div className="now">
          <img src={`/art/${emote}.webp`} alt="" width="110" height="110" />
          <p className="light big" role="status" data-on={known?.online || undefined}>
            {answer}
          </p>
        </div>
        {known && (
          <dl className="figures">
            {figures.map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        )}
      </Module>
    </>
  );
}
