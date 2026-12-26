// Types mirror api/src/abbybot_api/admin.py. Discord IDs are strings (64-bit integers).

import { type Locale, type Modules, type Problem, request } from "../api";

export interface Gate {
  name: string;
  open: boolean;
}

export type ServiceName = "bot" | "worker" | "database" | "redis" | "storage";

export interface AdminOverview {
  version: string;
  latency_ms: number | null;
  services: Record<ServiceName, boolean>;
  servers: number;
  members: number;
  joined_lately: number;
  left: number;
  languages: Partial<Record<Locale, number>>;
  errors_lately: number;
}

export interface AdminServer {
  id: string;
  name: string;
  owner_id: string;
  members: number;
  locale: Locale;
  joined_at: string;
  left_at: string | null;
  modules: (keyof Modules)[];
  problems: Problem[];
  blocked: boolean;
}

export interface RemovalRequest {
  block: boolean;
  reason: string;
  announce: boolean;
  message: string;
}

export interface Removal {
  left: boolean;
  announced: boolean;
}

export interface BlockedServer {
  id: string;
  name: string;
  reason: string;
  blocked_at: string;
}

export interface AdminHistory {
  total: number;
  page_size: number;
  actions: {
    id: string;
    admin_id: string;
    admin_name: string;
    action: "remove" | "block" | "unblock";
    outcome: "started" | "done" | "pending" | "failed" | "cancelled";
    server_id: string;
    server_name: string;
    reason: string | null;
    at: string;
  }[];
}

export interface AdminServers {
  total: number;
  page_size: number;
  servers: AdminServer[];
}

export interface AdminError {
  code: string;
  source: "bot" | "worker" | "api";
  place: string;
  type: string;
  detail: string | null;
  location: string;
  trace: string;
  version: string;
  count: number;
  first_at: string;
  last_at: string;
  servers: { id: string; name: string; count: number }[];
}

export interface AdminErrors {
  total: number;
  page_size: number;
  errors: AdminError[];
}

export interface AdminCommand {
  command: string;
  done: number;
  refused: number;
  failed: number;
}

export interface AdminJobs {
  images: {
    waiting: number;
    running: number;
    done: number;
    failed: Record<string, number>;
    seconds: number | null;
  };
  cleanup: {
    at: number;
    guilds: number;
    users: number;
    image_jobs: number;
    stuck_jobs: number;
  } | null;
  alerts: boolean;
}

export const PERIODS = [1, 7, 30, 365] as const; // days
export type Period = (typeof PERIODS)[number];

export const adminApi = {
  loginUrl: "/api/auth/login?admin=true",
  gate: () => request<Gate>("/admin/session"),
  enter: (password: string) =>
    request<Gate>("/admin/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    }),
  close: () => request<void>("/admin/session", { method: "DELETE" }),
  overview: () => request<AdminOverview>("/admin/overview"),
  servers: (search: string, left: boolean, page: number) =>
    request<AdminServers>(
      `/admin/servers?${new URLSearchParams({ search, left: String(left), page: String(page) })}`,
    ),
  errors: (search: string, page: number) =>
    request<AdminErrors>(`/admin/errors?${new URLSearchParams({ search, page: String(page) })}`),
  remove: (id: string, body: RemovalRequest) =>
    request<Removal>(`/admin/servers/${id}/removal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  blocks: () => request<BlockedServer[]>("/admin/blocks"),
  unblock: (id: string) => request<void>(`/admin/blocks/${id}`, { method: "DELETE" }),
  history: (page: number) => request<AdminHistory>(`/admin/history?page=${page}`),
  jobs: () => request<AdminJobs>("/admin/jobs"),
  testAlerts: () => request<void>("/admin/alerts/test", { method: "POST" }),
  commands: (days: Period) => request<AdminCommand[]>(`/admin/commands?days=${days}`),
};
