import { ChevronDown, LogOut, UserRound } from "lucide-react";
import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import { api } from "../api";
import { avatarUrl } from "../cdn";
import { useI18n } from "../i18n";
import { useSession } from "../session";
import { guardLink, mayLeave } from "../unsaved";
import { useDismiss } from "../useDismiss";
import { Avatar, ServerTag } from "./Avatar";
import { LanguagePicker } from "./LanguagePicker";
import { ProfileHeader, ProfileNames } from "./ProfileHeader";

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

  return (
    <div className="user-menu" ref={root}>
      {open && (
        <div className="popover profile-card" role="dialog" aria-label={t("nav.account")}>
          <ProfileHeader user={user} />
          <div className="profile-body">
            <ProfileNames user={user} />
            <Link
              className="button"
              to="/profile"
              onClick={(event) => {
                guardLink(event);
                setOpen(false);
              }}
            >
              <UserRound size={18} />
              {t("profile.title")}
            </Link>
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
