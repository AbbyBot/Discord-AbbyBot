import type { CSSProperties, ReactNode } from "react";

/**
 * "Screenshots" of Discord and of the dashboard, drawn as SVG: sharp at any size, light, and in the
 * visitor's language. SVG does not wrap text, so it is measured roughly here.
 */

type Person = "mika" | "leo" | "ren" | "vale";
type Author = Person | "abby";

export interface Embed {
  title?: string;
  text?: string;
  fields?: [string, string][];
  thumb?: Person;
}

export interface Message {
  by: Author;
  at: string;
  /** "Mika used /warn", above AbbyBot's answer. */
  used?: [Person, string];
  text?: string;
  embed?: Embed;
}

export const NAMES: Record<Author, string> = {
  abby: "AbbyBot",
  mika: "Mika",
  leo: "Leo",
  ren: "Ren",
  vale: "Vale",
};

const HAIR: Record<Person, [background: string, hair: string, skin: string, shape: string]> = {
  mika: ["#f2a7b8", "#5b2436", "#ffdcc2", "M4 24C2 8 11 3 20 3s18 5 16 21l-4 9c1-9-1-14-3-17-6 1-13 0-17-4-3 4-5 11-4 21z"],
  leo: ["#7cc4a1", "#3a2a1d", "#d99e74", "M7 19C5 9 11 4 20 4s15 5 13 15l-3-5-4 1-4-3-5 3-5-1z"],
  ren: ["#f4c95d", "#26305e", "#f6cfae", "M5 21C3 9 10 3 21 3c10 0 16 8 13 19l-4-8-6 2 1-4-8 5 0-3-7 3z"],
  vale: ["#9db8f5", "#a63d2f", "#f3c4a0", "M3 27C1 10 9 3 20 3s19 7 17 24l-6 8c2-9 0-15-2-18-5 0-9-2-12-5-2 4-5 5-7 6-1 5-1 11 1 17z"],
};

function Face({ who, x, y, size = 40 }: { who: Author; x: number; y: number; size?: number }) {
  if (who === "abby") {
    return (
      <svg x={x} y={y} width={size} height={size} viewBox="0 0 40 40">
        <image href="/art/avatar.webp" width="40" height="40" style={{ clipPath: "circle(20px)" }} />
      </svg>
    );
  }
  const [background, hair, skin, shape] = HAIR[who];
  return (
    <svg x={x} y={y} width={size} height={size} viewBox="0 0 40 40">
      <g style={{ clipPath: "circle(20px at 20px 20px)" }}>
        <rect width="40" height="40" fill={background} />
        <path d="M7 42c0-9 6-12 13-12s13 3 13 12z" fill={hair} opacity=".55" />
        <rect x="16" y="26" width="8" height="8" fill={skin} />
        <ellipse cx="20" cy="20" rx="10.5" ry="11.5" fill={skin} />
        <path d={shape} fill={hair} />
        <circle cx="15.5" cy="21.5" r="1.5" fill="#20151a" />
        <circle cx="24.5" cy="21.5" r="1.5" fill="#20151a" />
        <path d="M17 26q3 2.4 6 0" stroke="#20151a" strokeWidth="1.2" fill="none" strokeLinecap="round" />
      </g>
    </svg>
  );
}

const NARROW = /[iljtfrI.,:;!¡|'() ]/;
const WIDE = /[mwMWQOGD@—]/;
const measure = (text: string, size: number) =>
  [...text].reduce((sum, c) => sum + (NARROW.test(c) ? 0.31 : WIDE.test(c) ? 0.84 : 0.56), 0) * size;

function wrap(text: string, width: number, size: number): string[] {
  const lines: string[] = [];
  for (const paragraph of text.split("\n")) {
    let line = "";
    for (const word of paragraph.split(" ")) {
      const longer = line ? `${line} ${word}` : word;
      if (line && measure(longer.replaceAll("**", ""), size) > width) {
        lines.push(line);
        line = word;
      } else line = longer;
    }
    lines.push(line);
  }
  return lines;
}

/** `**bold**`, @mentions and #channels, like Discord shows them. */
function Rich({ line }: { line: string }) {
  return line.split(/(\*\*[^*]+\*\*|[@#][\p{L}\d-]+)/u).map((part, index) => {
    if (part.startsWith("**")) {
      return (
        <tspan key={index} fontWeight="700">
          {part.slice(2, -2)}
        </tspan>
      );
    }
    const mention = /^[@#]\p{L}/u.test(part);
    return (
      <tspan key={index} fill={mention ? "#aebfff" : undefined} fontWeight={mention ? 600 : undefined}>
        {part}
      </tspan>
    );
  });
}

function Lines({ lines, x, y, size, color }: { lines: string[]; x: number; y: number; size: number; color?: string }) {
  return lines.map((line, index) => (
    <text key={index} x={x} y={y + index * size * 1.42} fontSize={size} fill={color ?? "#dfe5f8"} xmlSpace="preserve">
      <Rich line={line} />
    </text>
  ));
}

const WIDTH = 480;
const LEFT = 74;
const TEXT = 16;
const STEP = TEXT * 1.42;

function EmbedBox({ embed, y }: { embed: Embed; y: number }): { node: ReactNode; height: number } {
  const inner = WIDTH - LEFT - 40 - (embed.thumb ? 76 : 0);
  const title = embed.title ? wrap(embed.title, inner, TEXT) : [];
  const text = embed.text ? wrap(embed.text, inner, 15) : [];
  let at = y + 27;
  const parts: ReactNode[] = [];
  if (title.length) {
    parts.push(
      <g key="title" fontWeight="700">
        <Lines lines={title} x={LEFT + 18} y={at} size={TEXT} color="#fff" />
      </g>,
    );
    at += title.length * STEP + 2;
  }
  if (text.length) {
    parts.push(<Lines key="text" lines={text} x={LEFT + 18} y={at} size={15} />);
    at += text.length * 15 * 1.42;
  }
  for (const [name, value] of embed.fields ?? []) {
    const lines = wrap(value, inner, 15);
    parts.push(
      <g key={name}>
        <text x={LEFT + 18} y={at + 4} fontSize="13.5" fontWeight="700" fill="#fff">
          {name}
        </text>
        <Lines lines={lines} x={LEFT + 18} y={at + 25} size={15} />
      </g>,
    );
    at += 28 + lines.length * 15 * 1.42;
  }
  const height = Math.max(at - y - 8, embed.thumb ? 88 : 0);
  return {
    height,
    node: (
      <g>
        <rect x={LEFT} y={y} width={WIDTH - LEFT - 18} height={height} rx="5" fill="#222b4a" />
        <path d={`M${LEFT + 5} ${y}v${height}a5 5 0 0 1-5-5V${y + 5}a5 5 0 0 1 5-5z`} fill="#4aa8e8" />
        {parts}
        {embed.thumb && <Face who={embed.thumb} x={WIDTH - 98} y={y + 14} size={62} />}
      </g>
    ),
  };
}

function MessageRow({ message, y, app }: { message: Message; y: number; app: string }) {
  const parts: ReactNode[] = [];
  let at = y;
  if (message.used) {
    const [who, line] = message.used;
    parts.push(
      <g key="used">
        <path d={`M38 ${at + 22}v-7q0-5 5-5h26`} stroke="#4b5a8c" strokeWidth="2" fill="none" />
        <Face who={who} x={LEFT} y={at + 1} size={18} />
        <text x={LEFT + 25} y={at + 15} fontSize="13.5" fill="#a3b1d6">
          <Rich line={line} />
        </text>
      </g>,
    );
    at += 25;
  }
  const name = NAMES[message.by];
  const after = LEFT + measure(name, TEXT) * 1.1 + 7; // bold
  const badge = message.by === "abby" ? measure(app, 10.5) + 12 : 0;
  parts.push(
    <g key="author">
      <Face who={message.by} x={18} y={at} />
      <text x={LEFT} y={at + 15} fontSize={TEXT} fontWeight="700" fill={badge ? "#ffe98a" : "#fff"}>
        {name}
      </text>
      {badge > 0 && (
        <>
          <rect x={after} y={at + 2} width={badge} height="16" rx="4" fill="#5865f2" />
          <text x={after + badge / 2} y={at + 14} fontSize="10.5" fontWeight="700" fill="#fff" textAnchor="middle">
            {app}
          </text>
        </>
      )}
      <text x={after + (badge ? badge + 9 : 0)} y={at + 15} fontSize="12.5" fill="#8b99c2">
        {message.at}
      </text>
    </g>,
  );
  at += 38;
  if (message.text) {
    const lines = wrap(message.text, WIDTH - LEFT - 20, TEXT);
    parts.push(<Lines key="text" lines={lines} x={LEFT} y={at} size={TEXT} />);
    at += lines.length * STEP;
  }
  if (message.embed) {
    const box = EmbedBox({ embed: message.embed, y: at - 10 });
    parts.push(<g key="embed">{box.node}</g>);
    at += box.height + 2;
  }
  return { node: parts, end: at + 8 };
}

interface ChatProps {
  /** What the picture shows, for people who cannot see it. */
  label: string;
  channel: string;
  messages: Message[];
  app: string;
  /** Only the top, in the proportions of a small picture. */
  thumb?: boolean;
  /** The messages arrive one by one. */
  play?: boolean;
}

/** Three dots: AbbyBot is writing. */
function Typing({ y }: { y: number }) {
  return (
    <g className="writing" fill="#a3b1d6">
      {[0, 1, 2].map((dot) => (
        <circle key={dot} cx={LEFT + 6 + dot * 13} cy={y + 20} r="4" />
      ))}
    </g>
  );
}

const THUMB = { width: 480, height: 286 };

/** A Discord channel with a few messages. As tall as they need. */
export function Chat({ label, channel, messages, app, thumb, play }: ChatProps) {
  let y = 66;
  const rows = messages.map((message, index) => {
    const row = MessageRow({ message, y, app });
    const start = y;
    y = row.end;
    return (
      <g key={index} style={{ "--turn": index } as CSSProperties}>
        {play && message.by === "abby" && <Typing y={start} />}
        <g className={play ? "arriving" : undefined}>{row.node}</g>
      </g>
    );
  });
  const box = thumb ? `0 0 ${THUMB.width} ${THUMB.height}` : `0 0 ${WIDTH} ${y + 6}`;
  return (
    <svg className="capture" role="img" aria-label={label} viewBox={box}>
      <rect width={WIDTH} height={y + 6} fill="#171f3a" />
      <rect width={WIDTH} height="46" fill="#111830" />
      <text x="20" y="31" fontSize="22" fontWeight="500" fill="#7f8dba">
        #
      </text>
      <text x="42" y="29.5" fontSize="16" fontWeight="700" fill="#fff">
        {channel}
      </text>
      {rows}
    </svg>
  );
}

export interface PanelCopy {
  label: string;
  server: string;
  nav: string[];
  title: string;
  text: string;
  message: string;
  channelLabel: string;
  channel: string;
  messageLabel: string;
  template: string;
  previewLabel: string;
  preview: string;
  test: string;
  pending: string;
  discard: string;
  save: string;
}

const W = 860;

/** The dashboard, while someone edits the welcome message. */
export function PanelCapture({ copy, app, thumb }: { copy: PanelCopy; app: string; thumb?: boolean }) {
  const play = (name: string) => (thumb ? undefined : name);
  const save = measure(copy.save, 14.5) + 36;
  return (
    <svg className="capture panel-capture" role="img" aria-label={copy.label} viewBox={thumb ? "0 0 560 333" : `0 0 ${W} 520`}>
      <rect width={W} height="520" fill="#121c38" />
      <rect width={W} height="58" fill="#0d152b" />
      <path d={`M0 58h${W}`} stroke="#2b3a6b" />
      <image href="/art/avatar.webp" x="24" y="13" width="32" height="32" style={{ clipPath: "inset(0 round 9px)" }} />
      <text x="66" y="35" fontSize="17" fontWeight="700" fill="#e9eefc">
        AbbyBot
      </text>
      <rect x="160" y="11" width="210" height="36" rx="8" fill="#080e1f" stroke="#2b3a6b" />
      <rect x="169" y="18" width="22" height="22" rx="7" fill="#4aa8e8" />
      <text x="201" y="34.5" fontSize="15" fill="#e9eefc">
        {copy.server}
      </text>
      <path d="m346 26 5 5 5-5" stroke="#a3b1d6" strokeWidth="2" fill="none" />
      <Face who="vale" x={W - 60} y={12} size={34} />

      {copy.nav.map((item, index) => {
        const active = index === 1;
        const y = 84 + index * 42;
        return (
          <g key={item}>
            {active && <rect x="16" y={y} width="180" height="38" rx="8" fill="#22305e" />}
            <circle cx="37" cy={y + 19} r="5.5" fill="none" stroke={active ? "#ffe98a" : "#a3b1d6"} strokeWidth="2" />
            <text x="54" y={y + 24} fontSize="15" fontWeight="500" fill={active ? "#e9eefc" : "#a3b1d6"}>
              {item}
            </text>
            {[1, 3, 4, 5].includes(index) && <circle cx="180" cy={y + 19} r="4" fill="#4fc38a" />}
          </g>
        );
      })}

      <text x="228" y="110" fontSize="25" fontWeight="700" fill="#e9eefc">
        {copy.title}
      </text>
      <text x="228" y="134" fontSize="14.5" fill="#a3b1d6">
        {copy.text}
      </text>

      <rect x="228" y="152" width="608" height="280" rx="8" fill="#18244a" />
      <text x="248" y="182" fontSize="15.5" fontWeight="600" fill="#e9eefc">
        {copy.message}
      </text>
      <rect x="772" y="165" width="44" height="24" rx="12" fill="#ffe98a" />
      <circle cx="804" cy="177" r="9" fill="#1c1a08" />
      <path d="M248 202h568" stroke="#2b3a6b" />

      <text x="248" y="228" fontSize="14" fontWeight="600" fill="#e9eefc">
        {copy.channelLabel}
      </text>
      <rect x="248" y="237" width="272" height="36" rx="8" fill="#080e1f" stroke="#2b3a6b" />
      <text x="262" y="260" fontSize="15" fill="#e9eefc">
        <tspan fill="#a3b1d6"># </tspan>
        {copy.channel}
      </text>
      <text x="248" y="299" fontSize="14" fontWeight="600" fill="#e9eefc">
        {copy.messageLabel}
      </text>
      <rect x="248" y="308" width="272" height="106" rx="8" fill="#080e1f" stroke="#ffe98a" strokeWidth="1.5" />
      <g className={play("typed")}>
        <Lines lines={wrap(copy.template, 244, 14.5)} x={262} y={333} size={14.5} />
      </g>

      <text x="544" y="228" fontSize="14" fontWeight="600" fill="#e9eefc">
        {copy.previewLabel}
      </text>
      <rect x="544" y="237" width="272" height="124" rx="8" fill="#121a35" />
      <Face who="abby" x={556} y={249} size={34} />
      <text x="600" y="263" fontSize="14.5" fontWeight="700" fill="#ffe98a">
        AbbyBot
      </text>
      <rect x="662" y="251" width={measure(app, 10) + 11} height="15" rx="4" fill="#5865f2" />
      <text x={662 + (measure(app, 10) + 11) / 2} y="262" fontSize="10" fontWeight="700" fill="#fff" textAnchor="middle">
        {app}
      </text>
      <g className={play("previewed")}>
        <Lines lines={wrap(copy.preview, 200, 14.5)} x={600} y={286} size={14.5} />
      </g>
      <rect x="544" y="375" width={measure(copy.test, 14.5) + 34} height="38" rx="8" fill="#22305e" stroke="#2b3a6b" />
      <text x="561" y="399" fontSize="14.5" fontWeight="600" fill="#e9eefc">
        {copy.test}
      </text>

      <g className={play("unsaved")}>
        <rect x="228" y="450" width="608" height="54" rx="8" fill="#080e1f" stroke="#2b3a6b" />
        <text x="248" y="482" fontSize="14.5" fill="#e9eefc">
          {copy.pending}
        </text>
        <text x={820 - save} y="482" fontSize="14.5" fontWeight="600" fill="#e9eefc" textAnchor="end">
          {copy.discard}
        </text>
        <rect x={828 - save} y="459" width={save} height="36" rx="8" fill="#ffe98a" />
        <text x={828 - save / 2} y="482" fontSize="14.5" fontWeight="600" fill="#1c1a08" textAnchor="middle">
          {copy.save}
        </text>
      </g>
    </svg>
  );
}
