import { useSyncExternalStore } from "react";

import type { Guild, Profile } from "../api";
import { decorationUrl, guildIconUrl, tagBadgeUrl } from "../cdn";

const motion = window.matchMedia("(prefers-reduced-motion: reduce)");

function useReducedMotion(): boolean {
  return useSyncExternalStore(
    (notify) => {
      motion.addEventListener("change", notify);
      return () => motion.removeEventListener("change", notify);
    },
    () => motion.matches,
  );
}

/** An avatar with its decoration, which is a slightly larger picture on top. */
export function Avatar({
  src,
  decoration,
  size,
}: {
  src: string;
  decoration?: string | null;
  size: number;
}) {
  const still = useReducedMotion();
  return (
    <span className="avatar" style={{ width: size, height: size }}>
      <img src={src} alt="" />
      {decoration && (
        <img className="avatar-decoration" src={decorationUrl(decoration, !still)} alt="" />
      )}
    </span>
  );
}

export function ServerTag({ tag }: { tag: NonNullable<Profile["tag"]> }) {
  return (
    <span className="server-tag">
      {tag.badge && <img src={tagBadgeUrl(tag.guild_id, tag.badge)} alt="" />}
      {tag.text}
    </span>
  );
}

export function GuildIcon({ guild }: { guild: Guild }) {
  const url = guildIconUrl(guild);
  const initials = guild.name
    .split(/\s+/)
    .slice(0, 3)
    .map((word) => [...word][0])
    .join("");
  return url ? (
    <img className="guild-icon" src={url} alt="" />
  ) : (
    <span className="guild-icon" aria-hidden="true">
      {initials}
    </span>
  );
}
