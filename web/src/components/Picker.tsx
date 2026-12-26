import { Check, ChevronDown, Search, X } from "lucide-react";
import {
  type KeyboardEvent,
  type ReactNode,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import { useI18n } from "../i18n";
import { useDismiss } from "../useDismiss";

export interface Option {
  id: string;
  label: string;
  icon?: ReactNode;
  /** Heading this option is listed under. Options must come already sorted by group. */
  group?: string;
  /** Short remark on the right, e.g. why it is disabled. */
  note?: string;
  disabled?: boolean;
}

interface Props {
  label: string;
  hideLabel?: boolean;
  options: Option[];
  value: string[];
  multiple?: boolean;
  placeholder: string;
  /** Without it there is no search box (short lists). */
  searchLabel?: string;
  /** Shown for a chosen ID that is not among the options, e.g. a deleted channel. */
  missing?: { label: string; icon?: ReactNode };
  onChange: (value: string[]) => void;
}

const POPOVER_SPACE = 340;

/** Lower case and without accents: "musica" finds "Música". */
export const normalize = (text: string) =>
  text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();

/** A dropdown with search. Works with the mouse, touch and the keyboard. */
export function Picker({
  label,
  hideLabel,
  options,
  value,
  multiple = false,
  placeholder,
  searchLabel,
  missing,
  onChange,
}: Props) {
  const { t } = useI18n();
  const id = useId();
  const [open, setOpen] = useState(false);
  const [upwards, setUpwards] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const popover = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);

  const words = normalize(query).split(/\s+/).filter(Boolean);
  const shown = options.filter((option) => {
    const text = normalize(`${option.label} ${option.group ?? ""}`);
    return words.every((word) => text.includes(word));
  });
  const chosen = value.map(
    (chosenId) =>
      options.find((option) => option.id === chosenId) ?? {
        id: chosenId,
        label: missing?.label ?? chosenId,
        icon: missing?.icon,
      },
  );
  const single = multiple ? undefined : chosen[0];

  function show() {
    const box = trigger.current?.getBoundingClientRect();
    const below = box ? window.innerHeight - box.bottom : POPOVER_SPACE;
    setUpwards(box !== undefined && below < POPOVER_SPACE && box.top > below);
    setQuery("");
    const current = options.findIndex((option) => value.includes(option.id));
    setActive(multiple || current < 0 ? 0 : current);
    setOpen(true);
  }

  function close(refocus: boolean) {
    setOpen(false);
    if (refocus) trigger.current?.focus();
  }

  useDismiss(root, open, (reason) => close(reason === "escape"));

  // The search box (or the list itself, without one) takes the keyboard.
  useLayoutEffect(() => {
    if (open) popover.current?.querySelector<HTMLElement>("[data-focus]")?.focus();
  }, [open]);

  useEffect(() => {
    if (open) list.current?.querySelector('[data-active="true"]')?.scrollIntoView({ block: "nearest" });
  }, [open, active, query]);

  function choose(option: Option | undefined) {
    if (!option || (option.disabled && !value.includes(option.id))) return;
    if (!multiple) {
      onChange([option.id]);
      close(true);
      return;
    }
    onChange(
      value.includes(option.id) ? value.filter((v) => v !== option.id) : [...value, option.id],
    );
  }

  function onKeyDown(event: KeyboardEvent) {
    const last = shown.length - 1;
    const moves: Record<string, number> = {
      ArrowDown: active >= last ? 0 : active + 1,
      ArrowUp: active <= 0 ? last : active - 1,
      PageDown: Math.min(last, active + 8),
      PageUp: Math.max(0, active - 8),
    };
    const next = moves[event.key];
    if (next !== undefined) {
      event.preventDefault();
      setActive(Math.max(0, next));
    } else if (event.key === "Enter" || (event.key === " " && !searchLabel)) {
      event.preventDefault();
      choose(shown[active]);
    }
  }

  const keyboard = {
    "data-focus": true,
    "aria-controls": `${id}-list`,
    "aria-activedescendant": shown[active] ? `${id}-${shown[active].id}` : undefined,
    onKeyDown,
  };

  return (
    <div className="field" ref={root}>
      <span id={`${id}-label`} className={hideLabel ? "visually-hidden" : "label"}>
        {label}
      </span>

      {multiple && chosen.length > 0 && (
        <ul className="chips">
          {chosen.map((option) => (
            <li key={option.id}>
              {option.icon}
              <span>{option.label}</span>
              <button
                type="button"
                aria-label={t("common.remove", { name: option.label })}
                onClick={() => onChange(value.filter((v) => v !== option.id))}
              >
                <X size={14} />
              </button>
            </li>
          ))}
        </ul>
      )}

      <div className="picker">
        <button
          ref={trigger}
          type="button"
          className="picker-trigger"
          aria-haspopup="listbox"
          aria-expanded={open}
          aria-labelledby={`${id}-label ${id}-value`}
          onClick={() => (open ? close(true) : show())}
          onKeyDown={(event) => {
            if (!open && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
              event.preventDefault();
              show();
            }
          }}
        >
          {single?.icon}
          <span id={`${id}-value`} className={single ? "" : "muted"}>
            {single?.label ?? placeholder}
          </span>
          <ChevronDown size={18} className="picker-arrow" />
        </button>

        {open && (
          <div ref={popover} className="popover picker-popover" data-up={upwards || undefined}>
            {searchLabel && (
              <div className="picker-search">
                <Search size={16} />
                <input
                  {...keyboard}
                  type="text"
                  role="combobox"
                  aria-expanded="true"
                  aria-autocomplete="list"
                  aria-label={searchLabel}
                  placeholder={searchLabel}
                  autoComplete="off"
                  spellCheck={false}
                  value={query}
                  onChange={(event) => {
                    setQuery(event.target.value);
                    setActive(0);
                  }}
                />
              </div>
            )}
            <div
              ref={list}
              id={`${id}-list`}
              className="picker-list"
              role="listbox"
              aria-labelledby={`${id}-label`}
              aria-multiselectable={multiple || undefined}
              tabIndex={-1}
              // Keep the keyboard in the search box after choosing with the mouse.
              onMouseDown={(event) => event.preventDefault()}
              {...(searchLabel ? {} : keyboard)}
            >
              {shown.map((option, index) => {
                const selected = value.includes(option.id);
                const heading = option.group !== shown[index - 1]?.group && option.group;
                return (
                  <div key={option.id} role="presentation">
                    {heading && (
                      <div className="picker-group" role="presentation">
                        {heading}
                      </div>
                    )}
                    <div
                      id={`${id}-${option.id}`}
                      role="option"
                      className="picker-option"
                      aria-selected={selected}
                      aria-disabled={(option.disabled && !selected) || undefined}
                      data-active={index === active}
                      onPointerMove={() => index !== active && setActive(index)}
                      onClick={() => choose(option)}
                    >
                      {option.icon}
                      <span className="picker-label">{option.label}</span>
                      {option.note && <span className="picker-note">{option.note}</span>}
                      {selected && <Check size={16} className="picker-check" />}
                    </div>
                  </div>
                );
              })}
            </div>
            {shown.length === 0 && (
              <p className="picker-empty" role="status">
                {t("picker.empty", { query })}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
