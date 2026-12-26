import { Search } from "lucide-react";
import { useSearchParams } from "react-router";

import type { Locale } from "../api";
import { normalize } from "../components/Picker";
import { useI18n } from "../i18n";
import list from "./commands.json"; // generated: uv run python -m abbybot_bot.catalogue
import { useCopy } from "./hooks";
import { Module, PageHead } from "./parts";

interface Command {
  name: string;
  group: string;
  params: { name: string; required: boolean }[];
  description: Record<Locale, string>;
  permission: Record<Locale, string> | null;
}

const COMMANDS: Command[] = list;

export const countCommands = (group: string | null) =>
  COMMANDS.filter((command) => !group || command.group === group).length;

export const commandsNamed = (names: string[]) =>
  names.flatMap((name) => COMMANDS.filter((command) => command.name === name));

export function CommandList({ commands }: { commands: Command[] }) {
  const { locale } = useI18n();
  const { commands: c } = useCopy();
  return (
    <ul className="command-list">
      {commands.map((command) => (
        <li key={command.name}>
          <code>
            <b>/{command.name}</b>
            {command.params.map((param) => (
              <span key={param.name} data-optional={!param.required || undefined}>
                {param.name}
                {!param.required && ` (${c.optional})`}
              </span>
            ))}
          </code>
          <p>{command.description[locale]}</p>
          {command.permission && (
            <p className="muted">{c.needs.replace("{permission}", command.permission[locale])}</p>
          )}
        </li>
      ))}
    </ul>
  );
}

export function CommandsPage() {
  const { locale } = useI18n();
  const { commands: c } = useCopy();
  const [params, setParams] = useSearchParams();
  const query = params.get("q") ?? "";
  const group = params.get("group");

  const change = (name: "q" | "group", value: string | null) => {
    const next = new URLSearchParams(params);
    if (value) next.set(name, value);
    else next.delete(name);
    setParams(next, { replace: true });
  };

  const words = normalize(query.replace("/", "")).split(/\s+/).filter(Boolean);
  const found = COMMANDS.filter((command) => {
    if (group && command.group !== group) return false;
    const text = normalize(
      `${command.name} ${command.description[locale]} ${c.groups[command.group]} ${command.permission?.[locale] ?? ""}`,
    );
    return words.every((word) => text.includes(word));
  });

  return (
    <>
      <PageHead title={c.title} text={c.text} />
      <Module title={c.find}>
        <label className="search">
          <Search size={18} />
          <input
            type="search"
            aria-label={c.find}
            placeholder={c.search}
            value={query}
            onChange={(event) => change("q", event.target.value)}
          />
        </label>
        <div className="filters">
          {[[null, c.every] as const, ...Object.entries(c.groups)].map(([value, label]) => (
            <button
              key={label}
              type="button"
              className="gloss grey"
              aria-pressed={group === value}
              onClick={() => change("group", value)}
            >
              {label} ({countCommands(value)})
            </button>
          ))}
        </div>
      </Module>
      <p className="visually-hidden" role="status">
        {found.length}
      </p>
      {found.length === 0 && <p className="empty">{c.none.replace("{query}", query)}</p>}
      {Object.entries(c.groups).map(([value, title]) => {
        const commands = found.filter((command) => command.group === value);
        return (
          commands.length > 0 && (
            <Module key={value} title={title}>
              <CommandList commands={commands} />
            </Module>
          )
        );
      })}
    </>
  );
}
