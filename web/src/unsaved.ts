import { type MouseEvent, useEffect, useState } from "react";

// Unsaved edits live in GuildPage, but the links that would lose them are elsewhere. Like in
// Discord, those links do nothing and the save bar asks for attention instead.
let dirty = false;
const ATTEMPT = "abbybot:leave-attempt";

/** Protect unsaved edits. Returns a number that grows each time someone tries to leave. */
export function useUnsaved(value: boolean): number {
  const [attempts, setAttempts] = useState(0);
  useEffect(() => {
    dirty = value;
    if (!value) {
      setAttempts(0);
      return;
    }
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    const attempt = () => setAttempts((count) => count + 1);
    window.addEventListener("beforeunload", warn);
    window.addEventListener(ATTEMPT, attempt);
    return () => {
      dirty = false;
      window.removeEventListener("beforeunload", warn);
      window.removeEventListener(ATTEMPT, attempt);
    };
  }, [value]);

  useEffect(() => {
    if (attempts === 0) return;
    const calmDown = setTimeout(() => setAttempts(0), 3000);
    return () => clearTimeout(calmDown);
  }, [attempts]);
  return attempts;
}

/** Whether it is fine to leave the page now. */
export function mayLeave(): boolean {
  if (dirty) window.dispatchEvent(new Event(ATTEMPT));
  return !dirty;
}

export function guardLink(event: MouseEvent): void {
  if (!mayLeave()) event.preventDefault();
}
