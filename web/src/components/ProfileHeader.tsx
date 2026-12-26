import type { CSSProperties } from "react";

import type { Profile } from "../api";
import { avatarUrl, hex, nameplateUrl, userBannerUrl } from "../cdn";
import { Avatar, ServerTag } from "./Avatar";

// Discord names the nameplate palettes but does not publish their colours.
const PALETTES: Record<string, string> = {
  crimson: "#900007",
  berry: "#893a99",
  sky: "#0080b7",
  teal: "#086460",
  forest: "#2d5401",
  bubble_gum: "#dc3e97",
  violet: "#730bc8",
  cobalt: "#0131c2",
  clover: "#047b20",
  lemon: "#f6cd12",
  white: "#ffffff",
};

/** Banner and picture, like on top of a Discord profile. Names go below: `ProfileNames`. */
export function ProfileHeader({ user }: { user: Profile }) {
  return (
    <>
      <div
        className="profile-banner"
        style={{
          backgroundColor: user.accent_color ? hex(user.accent_color) : undefined,
          backgroundImage: user.banner ? `url("${userBannerUrl(user.id, user.banner)}")` : undefined,
        }}
      />
      <Avatar src={avatarUrl(user, true)} decoration={user.decoration} size={76} />
    </>
  );
}

export function ProfileNames({ user }: { user: Profile }) {
  const plate = user.nameplate && {
    "--plate": PALETTES[user.nameplate.palette] ?? "transparent",
    "--plate-image": `url("${nameplateUrl(user.nameplate.asset)}")`,
  };
  return (
    <div
      className="profile-names"
      style={(plate ?? undefined) as CSSProperties | undefined}
      data-plate={plate !== null || undefined}
    >
      <strong>{user.name}</strong>
      <p className="profile-handle">
        {user.username}
        {user.tag && <ServerTag tag={user.tag} />}
      </p>
    </div>
  );
}
