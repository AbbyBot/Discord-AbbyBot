import { Link, useNavigate } from "react-router";

import { api, avatarUrl, type User } from "../api";
import { useI18n } from "../i18n";
import { confirmLeave } from "../unsaved";
import { LanguageSwitch } from "./LanguageSwitch";

export function TopBar({ user }: { user: User }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const avatar = avatarUrl(user);

  async function logout() {
    if (!confirmLeave(t("save.leave"))) return;
    await api.logout().catch(() => undefined); // an expired session is already logged out
    navigate("/", { replace: true });
  }

  return (
    <header className="topbar">
      <Link
        to="/servers"
        className="brand"
        onClick={(event) => {
          if (!confirmLeave(t("save.leave"))) event.preventDefault();
        }}
      >
        <img src="/abby.png" alt="" />
        AbbyBot
      </Link>
      <div className="topbar-end">
        <LanguageSwitch />
        <span className="user">
          {avatar && <img src={avatar} alt="" />}
          <span>{user.name}</span>
        </span>
        <button className="button quiet" onClick={logout}>
          {t("nav.logout")}
        </button>
      </div>
    </header>
  );
}
