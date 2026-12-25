import { useEffect } from "react";

// Unsaved edits live in GuildPage, but links that would lose them are elsewhere (top bar).
let dirty = false;

export function useUnsaved(value: boolean): void {
  useEffect(() => {
    dirty = value;
    if (!value) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => {
      dirty = false;
      window.removeEventListener("beforeunload", warn);
    };
  }, [value]);
}

export function confirmLeave(message: string): boolean {
  return !dirty || window.confirm(message);
}
