import {
  Cake,
  DoorOpen,
  Hand,
  History,
  LayoutDashboard,
  type LucideIcon,
  ScrollText,
  ShieldCheck,
  SlidersHorizontal,
  Tags,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Navigate, NavLink, useParams } from "react-router";

import {
  api,
  ApiError,
  type GuildDetail,
  type Modules,
  type Settings,
  type SettingsPatch,
  type TestKind,
} from "../api";
import { ErrorNotice } from "../components/feedback";
import { Shell } from "../components/Shell";
import { GuildSkeleton } from "../components/Skeleton";
import { type Key, useI18n } from "../i18n";
import { useSession } from "../session";
import { useUnsaved } from "../unsaved";
import { useLoad } from "../useLoad";
import { HistorySection } from "./History";
import { OverviewSection } from "./Overview";
import {
  AutoroleSection,
  BirthdaySection,
  GeneralSection,
  GoodbyeSection,
  LogsSection,
  ModerationSection,
  type SectionProps,
  WelcomeSection,
} from "./sections";

const SECTIONS = {
  overview: OverviewSection,
  general: GeneralSection,
  welcome: WelcomeSection,
  goodbye: GoodbyeSection,
  birthday: BirthdaySection,
  autorole: AutoroleSection,
  moderation: ModerationSection,
  logs: LogsSection,
  history: HistorySection,
};
type SectionName = keyof typeof SECTIONS;

const SECTION_ICONS: Record<SectionName, LucideIcon> = {
  overview: LayoutDashboard,
  general: SlidersHorizontal,
  welcome: Hand,
  goodbye: DoorOpen,
  birthday: Cake,
  autorole: Tags,
  moderation: ShieldCheck,
  logs: ScrollText,
  history: History,
};

const GROUPS: { title: Key | null; sections: SectionName[] }[] = [
  { title: null, sections: ["overview", "general"] },
  { title: "group.members", sections: ["welcome", "goodbye", "birthday", "autorole", "moderation"] },
  { title: "group.activity", sections: ["logs", "history"] },
];

/** Which sections do something right now, to mark them in the navigation. */
function activeSections({ modules }: Settings): Set<SectionName> {
  const active = new Set<SectionName>();
  if (modules.welcome.enabled || modules.welcome.dm_enabled) active.add("welcome");
  if (modules.goodbye.enabled) active.add("goodbye");
  if (modules.birthday.enabled) active.add("birthday");
  if (modules.autorole.enabled) active.add("autorole");
  if (modules.moderation.enabled) active.add("moderation");
  const logs = Object.entries(modules).filter(([name]) => name.startsWith("log_"));
  if (logs.some(([, config]) => config.enabled)) active.add("logs");
  return active;
}

export function GuildNav({ guildId, settings }: { guildId: string; settings?: Settings }) {
  const { t } = useI18n();
  const active = settings ? activeSections(settings) : new Set<SectionName>();
  return (
    <nav className="sidenav" aria-label={t("nav.sections")}>
      {GROUPS.map(({ title, sections }) => (
        <div key={title ?? "main"}>
          {title && <h2>{t(title)}</h2>}
          <ul>
            {sections.map((name) => {
              const Icon = SECTION_ICONS[name];
              return (
                <li key={name}>
                  <NavLink to={`/servers/${guildId}${name === "overview" ? "" : `/${name}`}`} end>
                    <Icon size={18} />
                    {t(`section.${name}` as Key)}
                    {active.has(name) && (
                      <span className="on">
                        <span className="visually-hidden">({t("nav.on")})</span>
                      </span>
                    )}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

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
  const { guildId = "", section = "overview" } = useParams();
  const load = useCallback(() => api.guild(guildId), [guildId]);
  const { data, error, reload } = useLoad(load);
  if (!(section in SECTIONS)) return <Navigate to={`/servers/${guildId}`} replace />;
  if (error?.status === 401) return <Navigate to="/login?error=login_required" replace />;
  if (!data) {
    return (
      <Shell nav={error ? undefined : <GuildNav guildId={guildId} />}>
        {error ? (
          <ErrorNotice code={error.code} onRetry={reload} />
        ) : (
          <GuildSkeleton overview={section === "overview"} />
        )}
      </Shell>
    );
  }
  return <GuildEditor key={data.guild.id} loaded={data} section={section as SectionName} />;
}

function GuildEditor({ loaded, section }: { loaded: GuildDetail; section: SectionName }) {
  const { t, errorText } = useI18n();
  const { guilds, updateAccount } = useSession();
  const [detail, setDetail] = useState(loaded);
  const [saved, setSaved] = useState(detail.settings);
  const [draft, setDraft] = useState(detail.settings);
  const [status, setStatus] = useState<"idle" | "saving" | "done">("idle");
  const [problem, setProblem] = useState<string | null>(null);

  const patch = changes(saved, draft);
  const dirty = Object.keys(patch).length > 0;
  const leaveAttempts = useUnsaved(dirty);

  // Each section starts at the top, with its tab in view on small screens.
  useEffect(() => {
    document
      .querySelector(".sidenav [aria-current]")
      ?.scrollIntoView({ block: "nearest", inline: "center" });
    window.scrollTo(0, 0);
  }, [section]);

  useEffect(() => {
    if (status !== "done") return;
    const timer = setTimeout(() => setStatus("idle"), 3000);
    return () => clearTimeout(timer);
  }, [status]);

  /** What AbbyBot could not deliver may have changed. Not essential, so failures are ignored. */
  async function refresh() {
    try {
      setDetail(await api.guild(detail.guild.id));
    } catch {
      // The next visit will show it.
    }
  }

  async function test(kind: TestKind) {
    const module = kind === "welcome_dm" ? "welcome" : kind;
    try {
      await api.test(detail.guild.id, kind, draft.locale, { [module]: draft.modules[module] });
    } finally {
      void refresh();
    }
  }

  async function save() {
    setStatus("saving");
    setProblem(null);
    try {
      const settings = await api.save(detail.guild.id, patch);
      setSaved(settings);
      setDraft(settings);
      setStatus("done");
      await refresh();
    } catch (error) {
      setStatus("idle");
      setProblem(error instanceof ApiError ? error.code : "unexpected");
    }
  }

  /** Only what comes from Discord is replaced: settings being edited are left alone. */
  async function sync() {
    const fresh = await api.syncGuild(detail.guild.id);
    setDetail(fresh);
    updateAccount({
      guilds: guilds.map((guild) => (guild.id === fresh.guild.id ? fresh.guild : guild)),
    });
  }

  const props: SectionProps = {
    detail,
    sync,
    test,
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
    <Shell nav={<GuildNav guildId={detail.guild.id} settings={draft} />}>
        <fieldset disabled={status === "saving"}>
          <Section {...props} />
        </fieldset>
        {(dirty || status === "done") && (
          <div
            // A new key restarts the shake each time someone tries to leave.
            key={leaveAttempts}
            className="savebar"
            role="status"
            data-problem={problem !== null || undefined}
            data-shake={leaveAttempts > 0 || undefined}
          >
            <span>
              {problem
                ? errorText(problem)
                : t(!dirty ? "save.done" : leaveAttempts > 0 ? "save.pending" : "save.dirty")}
            </span>
            {dirty && (
              <div className="actions">
                <button
                  type="button"
                  className="button quiet"
                  disabled={status === "saving"}
                  onClick={() => {
                    setDraft(saved);
                    setProblem(null);
                  }}
                >
                  {t("save.discard")}
                </button>
                <button type="button" className="button primary" disabled={status === "saving"} onClick={save}>
                  {t(status === "saving" ? "save.saving" : "save.button")}
                </button>
              </div>
            )}
          </div>
        )}
    </Shell>
  );
}
