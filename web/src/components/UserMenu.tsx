import { ChevronDown, LogOut } from "lucide-react";
import { type CSSProperties, useRef, useState } from "react";
import { useNavigate } from "react-router";

import { api } from "../api";
import { avatarUrl, hex, nameplateUrl, userBannerUrl } from "../cdn";
import { useI18n } from "../i18n";
import { useSession } from "../session";
import { mayLeave } from "../unsaved";
import { useDismiss } from "../useDismiss";
import { Avatar, ServerTag } from "./Avatar";
import { LanguagePicker } from "./LanguagePicker";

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

/** The signed-in user; opens a small profile card, where the nameplate is shown. */
export function UserMenu() {
  const { t } = useI18n();
  const { user } = useSession();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useDismiss(root, open, (reason) => {
    setOpen(false);
    if (reason === "escape") trigger.current?.focus();
  });

  async function logout() {
    if (!mayLeave()) {
      setOpen(false);
      return;
    }
    await api.logout().catch(() => undefined); // an expired session is already logged out
    navigate("/", { replace: true });
  }

  const plate = user.nameplate && {
    "--plate": PALETTES[user.nameplate.palette] ?? "transparent",
    "--plate-image": `url("${nameplateUrl(user.nameplate.asset)}")`,
  };

  return (
    <div className="user-menu" ref={root}>
      {open && (
        <div className="popover profile-card" role="dialog" aria-label={t("nav.account")}>
          <div
            className="profile-banner"
            style={{
              backgroundColor: user.accent_color ? hex(user.accent_color) : undefined,
              backgroundImage: user.banner
                ? `url("${userBannerUrl(user.id, user.banner)}")`
                : undefined,
            }}
          />
          <Avatar src={avatarUrl(user, true)} decoration={user.decoration} size={76} />
          <div className="profile-body">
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
            <LanguagePicker />
            <button type="button" className="button danger" onClick={logout}>
              <LogOut size={18} />
              {t("nav.logout")}
            </button>
          </div>
        </div>
      )}
      <button
        ref={trigger}
        type="button"
        className="user-button"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={`${t("nav.account")}: ${user.name}`}
        onClick={() => setOpen(!open)}
      >
        <Avatar src={avatarUrl(user)} decoration={user.decoration} size={32} />
        <span className="user-names">
          <span>
            <strong>{user.name}</strong>
            {user.tag && <ServerTag tag={user.tag} />}
          </span>
        </span>
        <ChevronDown size={18} className="picker-arrow" />
      </button>
    </div>
  );
}
