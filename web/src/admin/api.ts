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
}

export interface AdminServers {
  total: number;
  page_size: number;
  servers: AdminServer[];
}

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
};
