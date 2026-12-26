// Types mirror api/src/abbybot_api/guilds.py. Discord IDs are strings (64-bit integers).

export type Locale = "en" | "es";
export type LogCategory = "moderation" | "members" | "messages" | "server" | "voice";

export interface Profile {
  id: string;
  name: string;
  username: string;
  avatar: string | null;
  banner: string | null;
  accent_color: number | null;
  decoration: string | null;
  nameplate: { asset: string; palette: string } | null;
  tag: { guild_id: string; text: string; badge: string | null } | null;
}

/** AbbyBot as it looks in one server. */
export interface BotProfile {
  id: string;
  name: string;
  avatar: string | null;
  guild_avatar: string | null;
  decoration: string | null;
}

export interface Guild {
  id: string;
  name: string;
  icon: string | null;
  banner: string | null;
  members: number | null;
  online: number | null;
  has_bot: boolean;
}

export interface Channel {
  id: string;
  name: string;
  type: number;
  parent_id: string | null;
  position: number;
  postable: boolean;
  writable: boolean;
}

export interface Role {
  id: string;
  name: string;
  /** One colour, two for a gradient, three for holographic. Empty: no colour. */
  colors: number[];
  icon: string | null;
  emoji: string | null;
  position: number;
  assignable: boolean;
}

export interface GoodbyeConfig {
  enabled: boolean;
  channel_id: string | null;
  message: string | null;
  embed: boolean;
}

export interface WelcomeConfig extends GoodbyeConfig {
  dm_enabled: boolean;
  dm_message: string | null;
}

export interface BirthdayConfig extends GoodbyeConfig {
  /** IANA name, like "America/Santiago" */
  timezone: string;
  hour: number;
}

export interface AutoroleConfig {
  enabled: boolean;
  role_ids: string[];
}

export interface LogConfig {
  enabled: boolean;
  channel_id: string | null;
  /** null = every event of the category */
  events: string[] | null;
  ignored_channel_ids: string[];
}

export interface ModerationConfig {
  enabled: boolean;
  notify: boolean;
  require_reason: boolean;
  /** Warnings from which each penalty applies. null = never */
  timeout_at: number | null;
  kick_at: number | null;
  ban_at: number | null;
  timeout_minutes: 10 | 60 | 1440 | 10080;
}

export interface Warning {
  id: string;
  user_id: string;
  user_name: string;
  moderator_name: string | null;
  reason: string | null;
  at: string;
}

export type Modules = {
  welcome: WelcomeConfig;
  goodbye: GoodbyeConfig;
  birthday: BirthdayConfig;
  autorole: AutoroleConfig;
  moderation: ModerationConfig;
} & Record<`log_${LogCategory}`, LogConfig>;

export interface Settings {
  locale: Locale;
  events_enabled: boolean;
  modules: Modules;
}

export interface GuildDetail {
  guild: Guild;
  bot: BotProfile;
  settings: Settings;
  channels: Channel[];
  roles: Role[];
  missing_permissions: string[];
  problems: Problem[];
}

/** Something AbbyBot tried to send or give, and could not. */
export interface Problem {
  module: keyof Modules;
  reason: "channel_missing" | "forbidden" | "roles_forbidden" | "failed";
  /** Unix time, in seconds */
  at: number;
}

export interface HistoryEntry {
  id: number;
  user_name: string | null;
  module: string;
  changes: Record<string, [before: unknown, after: unknown]>;
  at: string;
}

export type TestKind = "welcome" | "welcome_dm" | "goodbye" | "birthday" | `log_${LogCategory}`;

export interface Meta {
  invite_url: string;
  locales: Record<Locale, string>;
  log_categories: { id: LogCategory; events: string[] }[];
  default_messages: Record<Locale, Record<"welcome" | "goodbye" | "dm" | "birthday", string>>;
  max_message_length: number;
  max_autoroles: number;
  max_reason_length: number;
  sync_cooldown: number;
}

export interface BotStatus {
  online: boolean;
  latency_ms: number | null;
}

export interface Birthday {
  day: number;
  month: number;
}

/** What AbbyBot knows about the signed-in user. */
export interface AccountSettings {
  participates: boolean;
  birthday: Birthday | null;
}

/** For the public status page. */
export interface PublicStatus {
  online: boolean;
  latency_ms: number | null;
  servers: number;
  members: number;
}

export interface Account {
  user: Profile;
  guilds: Guild[];
}

export type SettingsPatch = Partial<Omit<Settings, "modules"> & Modules>;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  /** Seconds to wait before trying again, when the server says so. */
  readonly retryAfter: number | null;

  constructor(status: number, code: string, retryAfter: number | null = null) {
    super(code);
    this.status = status;
    this.code = code;
    this.retryAfter = retryAfter;
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new ApiError(0, "network");
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new ApiError(
      response.status,
      typeof detail === "string" ? detail : "unexpected",
      Number(response.headers.get("Retry-After")) || null,
    );
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

const put = <T,>(path: string, body: unknown) =>
  request<T>(path, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

export const api = {
  loginUrl: "/api/auth/login",
  meta: () => request<Meta>("/meta"),
  status: () => request<BotStatus>("/status"),
  me: () => request<Profile>("/me"),
  publicStatus: () => request<PublicStatus>("/public/status"),
  accountSettings: () => request<AccountSettings>("/me/settings"),
  setBirthday: (birthday: Birthday | null) => put<AccountSettings>("/me/birthday", { birthday }),
  setParticipation: (participates: boolean) =>
    put<AccountSettings>("/me/participation", { participates }),
  guilds: () => request<Guild[]>("/guilds"),
  guild: (id: string) => request<GuildDetail>(`/guilds/${id}`),
  sync: () => request<Account>("/sync", { method: "POST" }),
  syncGuild: (id: string) => request<GuildDetail>(`/guilds/${id}/sync`, { method: "POST" }),
  save: (id: string, patch: SettingsPatch) =>
    request<Settings>(`/guilds/${id}/settings`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    }),
  history: (id: string) => request<HistoryEntry[]>(`/guilds/${id}/history`),
  test: (id: string, kind: TestKind, locale: Locale, settings: SettingsPatch) =>
    request<void>(`/guilds/${id}/test`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind, locale, settings }),
    }),
  warnings: (id: string) => request<Warning[]>(`/guilds/${id}/warnings`),
  removeWarning: (id: string, warning: string) =>
    request<void>(`/guilds/${id}/warnings/${warning}`, { method: "DELETE" }),
  leave: (id: string, reason: string) =>
    request<{ announced: boolean }>(`/guilds/${id}/leave`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason }),
    }),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
};
