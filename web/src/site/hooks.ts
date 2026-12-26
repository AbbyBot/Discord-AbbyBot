import { useEffect, useState } from "react";

import { api, type PublicStatus } from "../api";
import { useI18n } from "../i18n";
import { copy } from "./copy";

/** Texts of the public website, in the visitor's language. */
export const useCopy = () => copy[useI18n().locale];

export function useTitle(title: string | null) {
  useEffect(() => {
    document.title = title ? `${title} · AbbyBot` : "AbbyBot";
    return () => {
      document.title = "AbbyBot";
    };
  }, [title]);
}

const INTERVAL = 60_000;

/** Whether AbbyBot is online, for anyone. Checked every minute while the page is visible. */
export function usePublicStatus(): PublicStatus | "loading" | "unknown" {
  const [status, setStatus] = useState<PublicStatus | "loading" | "unknown">("loading");
  useEffect(() => {
    const check = () => {
      if (!document.hidden) api.publicStatus().then(setStatus, () => setStatus("unknown"));
    };
    check();
    const timer = setInterval(check, INTERVAL);
    document.addEventListener("visibilitychange", check);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, []);
  return status;
}

const STILL_KEY = "abbybot-still";
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)");

/** Whether nothing should move: the visitor's system asks for it, or they paused the page. */
export function useStill() {
  const [reduced, setReduced] = useState(REDUCED.matches);
  const [paused, setPaused] = useState(() => localStorage.getItem(STILL_KEY) !== null);
  useEffect(() => {
    const update = () => setReduced(REDUCED.matches);
    REDUCED.addEventListener("change", update);
    return () => REDUCED.removeEventListener("change", update);
  }, []);
  const toggle = () => {
    if (paused) localStorage.removeItem(STILL_KEY);
    else localStorage.setItem(STILL_KEY, "1");
    setPaused(!paused);
  };
  return { still: reduced || paused, reduced, toggle };
}
