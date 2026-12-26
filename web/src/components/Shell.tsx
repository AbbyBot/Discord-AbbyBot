import { Unplug } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { useI18n } from "../i18n";
import { useSession } from "../session";
import { guardLink, mayLeave } from "../unsaved";
import { GuildIcon } from "./Avatar";
import { Picker } from "./Picker";
import { UserMenu } from "./UserMenu";

const SEARCH_FROM = 7; // with fewer servers a search box is just noise

/** Jump to the same section of another server. */
function GuildSwitcher() {
  const { t } = useI18n();
  const { guilds } = useSession();
  const { guildId = "", section } = useParams();
  const navigate = useNavigate();
  const options = guilds
    .filter((guild) => guild.has_bot)
    .map((guild) => ({ id: guild.id, label: guild.name, icon: <GuildIcon guild={guild} /> }));
  return (
    <div className="switcher">
      <Picker
        label={t("nav.server")}
        hideLabel
        options={options}
        value={options.some((option) => option.id === guildId) ? [guildId] : []}
        placeholder={t("nav.choose_server")}
        searchLabel={options.length >= SEARCH_FROM ? t("picker.search_servers") : undefined}
        onChange={([id]) => {
          if (id !== guildId && mayLeave()) {
            navigate(`/servers/${id}${section ? `/${section}` : ""}`);
          }
        }}
      />
    </div>
  );
}

/** Header on top; below it an optional side navigation and the content. */
export function Shell({ nav, children }: { nav?: ReactNode; children: ReactNode }) {
  const { t } = useI18n();
  const { guildId } = useParams();
  const { bot } = useSession();
  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/servers" className="brand" onClick={guardLink} title={t("nav.all_servers")}>
            <img src="/abby.png" alt="" />
            <span>AbbyBot</span>
          </Link>
          {guildId && <GuildSwitcher />}
          <UserMenu />
        </div>
      </header>
      <div className="page" data-nav={nav ? true : undefined}>
        {nav}
        <main>
          {bot?.online === false && (
            <p className="notice" role="status">
              <Unplug size={20} />
              {t("bot.offline")}
            </p>
          )}
          {children}
        </main>
      </div>
    </>
  );
}
