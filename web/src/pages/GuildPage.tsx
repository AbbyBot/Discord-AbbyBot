import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, NavLink, useParams } from "react-router";

import {
  api,
  ApiError,
  type GuildDetail,
  type Modules,
  type Settings,
  type SettingsPatch,
} from "../api";
import { ErrorNotice, Loading } from "../components/feedback";
import { type Key, useI18n } from "../i18n";
import { confirmLeave, useUnsaved } from "../unsaved";
import { useLoad } from "../useLoad";
import { GuildIcon } from "./ServersPage";
import {
  AutoroleSection,
  GeneralSection,
  GoodbyeSection,
  LogsSection,
  type SectionProps,
  WelcomeSection,
} from "./sections";

const SECTIONS = {
  general: GeneralSection,
  welcome: WelcomeSection,
  goodbye: GoodbyeSection,
  autorole: AutoroleSection,
  logs: LogsSection,
};
type SectionName = keyof typeof SECTIONS;

/** Only what changed, so other people's edits to other modules are kept. */
function changes(saved: Settings, draft: Settings): SettingsPatch {
  const differs = (a: unknown, b: unknown) => JSON.stringify(a) !== JSON.stringify(b);
  const modules = Object.fromEntries(
    Object.entries(draft.modules).filter(([name, value]) =>
      differs(value, saved.modules[name as keyof Modules]),
    ),
  );
  return {
    ...(draft.locale !== saved.locale && { locale: draft.locale }),
    ...(draft.events_enabled !== saved.events_enabled && { events_enabled: draft.events_enabled }),
    ...modules,
  };
}

export function GuildPage() {
  const { guildId = "", section = "general" } = useParams();
  const load = useCallback(() => api.guild(guildId), [guildId]);
  const { data, error, reload } = useLoad(load);
  if (!(section in SECTIONS)) return <Navigate to={`/servers/${guildId}`} replace />;
  if (error?.status === 401) return <Navigate to="/?error=login_required" replace />;
  if (error) return <ErrorNotice code={error.code} onRetry={reload} />;
  if (!data) return <Loading />;
  return <GuildEditor key={data.guild.id} detail={data} section={section as SectionName} />;
}

function GuildEditor({ detail, section }: { detail: GuildDetail; section: SectionName }) {
  const { t, errorText } = useI18n();
  const [saved, setSaved] = useState(detail.settings);
  const [draft, setDraft] = useState(detail.settings);
  const [status, setStatus] = useState<"idle" | "saving" | "done">("idle");
  const [problem, setProblem] = useState<string | null>(null);

  const patch = changes(saved, draft);
  const dirty = Object.keys(patch).length > 0;
  useUnsaved(dirty);

  useEffect(() => {
    if (status !== "done") return;
    const timer = setTimeout(() => setStatus("idle"), 3000);
    return () => clearTimeout(timer);
  }, [status]);

  async function save() {
    setStatus("saving");
    setProblem(null);
    try {
      const settings = await api.save(detail.guild.id, patch);
      setSaved(settings);
      setDraft(settings);
      setStatus("done");
    } catch (error) {
      setStatus("idle");
      setProblem(error instanceof ApiError ? error.code : "unexpected");
    }
  }

  const props: SectionProps = {
    detail,
    settings: draft,
    update: (change) => {
      setProblem(null);
      setDraft((current) => ({ ...current, ...change }));
    },
    updateModule: (name, change) => {
      setProblem(null);
      setDraft((current) => ({
        ...current,
        modules: { ...current.modules, [name]: { ...current.modules[name], ...change } },
      }));
    },
  };
  const Section = SECTIONS[section];

  return (
    <div className="guild">
      <nav aria-label={detail.guild.name}>
        <Link
          to="/servers"
          className="back"
          onClick={(event) => {
            if (!confirmLeave(t("save.leave"))) event.preventDefault();
          }}
        >
          ← {t("nav.servers")}
        </Link>
        <div className="guild-title">
          <GuildIcon guild={detail.guild} />
          <strong>{detail.guild.name}</strong>
        </div>
        <ul>
          {Object.keys(SECTIONS).map((name) => (
            <li key={name}>
              <NavLink
                to={`/servers/${detail.guild.id}${name === "general" ? "" : `/${name}`}`}
                end
              >
                {t(`section.${name}` as Key)}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <main>
        <fieldset disabled={status === "saving"}>
          <Section {...props} />
        </fieldset>
        {(dirty || status === "done") && (
          <div className="savebar" role="status" data-problem={problem !== null || undefined}>
            <span>
              {problem ? errorText(problem) : t(dirty ? "save.dirty" : "save.done")}
            </span>
            {dirty && (
              <div className="actions">
                <button
                  className="button quiet"
                  disabled={status === "saving"}
                  onClick={() => {
                    setDraft(saved);
                    setProblem(null);
                  }}
                >
                  {t("save.discard")}
                </button>
                <button className="button primary" disabled={status === "saving"} onClick={save}>
                  {t(status === "saving" ? "save.saving" : "save.button")}
                </button>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
