import "@fontsource/fira-sans-condensed/latin-600.css";
import "./site.css";

import { ChevronRight, Languages, LayoutDashboard, Pause, Play, Plus, RefreshCw } from "lucide-react";
import { type CSSProperties, type PointerEvent, useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, Route, Routes, useLocation } from "react-router";

import { api } from "../api";
import { useI18n } from "../i18n";
import { useLoad } from "../useLoad";
import { CommandsPage, countCommands } from "./Commands";
import { CommunityPage } from "./Community";
import { FEATURES } from "./copy";
import { FeaturePage, FeaturesPage } from "./Features";
import { HomePage } from "./Home";
import { useCopy, usePublicStatus, useStill, useTitle } from "./hooks";
import { STUDIO } from "./links";
import { Module } from "./parts";
import { PolicyPage } from "./Policies";
import { Sky } from "./Sky";
import { StatusPage } from "./Status";

function Strip({ motion }: { motion: ReturnType<typeof useStill> }) {
  const c = useCopy();
  const { locale, setLocale } = useI18n();
  const other = locale === "es" ? "en" : "es";
  return (
    <div className="strip">
      <span>{c.strip}</span>
      {!motion.reduced && (
        <button type="button" onClick={motion.toggle} aria-label={motion.still ? c.motion.play : c.motion.pause}>
          {motion.still ? <Play size={15} /> : <Pause size={15} />}
          <span>{motion.still ? c.motion.play : c.motion.pause}</span>
        </button>
      )}
      <button type="button" lang={other} onClick={() => setLocale(other)}>
        <Languages size={15} />
        {c.nav.language}
      </button>
    </div>
  );
}

function Banner({ still }: { still: boolean }) {
  const c = useCopy();
  return (
    <div className="banner">
      <Sky still={still} />
      <img src="/abby-cutout.webp" alt="" width="791" height="809" />
      <div>
        <Link to="/" className="wordmark" aria-label="AbbyBot">
          Abby<span>Bot</span>
        </Link>
        <p className="slogan">{c.slogan}</p>
        <p>{c.tagline}</p>
      </div>
    </div>
  );
}

function Bar() {
  const { nav } = useCopy();
  return (
    <nav className="bar" aria-label="AbbyBot">
      <NavLink to="/" end>
        {nav.home}
      </NavLink>
      <NavLink to="/features">{nav.features}</NavLink>
      <NavLink to="/commands">{nav.commands}</NavLink>
      <NavLink to="/status">{nav.status}</NavLink>
      <NavLink to="/community">{nav.community}</NavLink>
      <Link to="/servers" className="gloss">
        <LayoutDashboard size={17} />
        {nav.panel}
      </Link>
    </nav>
  );
}

function Corner() {
  const { corner, add } = useCopy();
  const invite = useLoad(api.meta).data?.invite_url;
  return (
    <Module title={corner.title}>
      <div className="corner">
        <div>
          <p className="big">{corner.lead}</p>
          <p className="blue">{corner.sub}</p>
        </div>
        <img src="/art/laptop.webp" alt="" width="84" height="84" />
      </div>
      <p>{corner.text}</p>
      <a className="gloss" href={invite} aria-disabled={!invite || undefined}>
        <Plus size={18} />
        {add}
      </a>
    </Module>
  );
}

/** Like the visitor counters of the time, but with something true. */
function Counter() {
  const { status: c, members, nav } = useCopy();
  const status = usePublicStatus();
  const known = typeof status === "object" ? status : null;
  const answer = known ? (known.online ? c.online : c.offline) : status === "loading" ? c.checking : c.unknown;
  return (
    <Module title={nav.status}>
      <p className="light" data-on={known?.online || undefined}>
        <Link to="/status">{answer}</Link>
      </p>
      {known && (
        <>
          <p className="muted">{members}</p>
          <p className="counter" aria-label={String(known.members)}>
            {[...String(known.members).padStart(7, "0")].map((digit, index) => (
              <span key={index} aria-hidden="true">
                <i style={{ "--digit": digit, "--index": index } as CSSProperties}>
                  {[..."0123456789"].map((number) => (
                    <b key={number}>{number}</b>
                  ))}
                </i>
              </span>
            ))}
          </p>
        </>
      )}
    </Module>
  );
}

function Explore() {
  const c = useCopy();
  const links: [to: string, label: string, count: number][] = [
    ["/features", c.nav.features, FEATURES.length],
    ...Object.entries(c.commands.groups).map(([group, label]): [string, string, number] => [
      `/commands?group=${group}`,
      `${c.nav.commands}: ${label.toLowerCase()}`,
      countCommands(group),
    ]),
  ];
  return (
    <Module title={c.explore}>
      <ul className="explore">
        {links.map(([to, label, count]) => (
          <li key={to}>
            <Link to={to}>
              <ChevronRight size={15} />
              {label}
              <span>{count}</span>
            </Link>
          </li>
        ))}
      </ul>
    </Module>
  );
}

function Jokes() {
  const { jokes } = useCopy();
  const [index, setIndex] = useState(() => Math.floor(Math.random() * jokes.list.length));
  return (
    <Module title={jokes.title}>
      <p className="joke" aria-live="polite">
        <span key={index}>{jokes.list[index]}</span>
      </p>
      <button type="button" className="gloss grey" onClick={() => setIndex((index + 1) % jokes.list.length)}>
        <RefreshCw size={16} />
        {jokes.another}
      </button>
    </Module>
  );
}

function Footer() {
  const c = useCopy();
  return (
    <footer className="site-footer">
      <div>
        <p className="wordmark small">
          Abby<span>Bot</span>
        </p>
        <p>
          © {new Date().getFullYear()} {c.footer.rights}
        </p>
      </div>
      <nav aria-label={c.footer.rules}>
        <Link to="/bot-policies">{c.footer.policies}</Link>
        <Link to="/user-responsibilities">{c.footer.responsibilities}</Link>
        <Link to="/community">{c.nav.community}</Link>
      </nav>
      <a href={STUDIO} className="studio">
        {c.footer.made}
        <img src="/art/reyes-and-friends.svg" alt="Reyes&Friends" width="125" height="37" />
      </a>
    </footer>
  );
}

/** Like the taskbar of the time: the light inside each button follows the pointer. */
function followPointer(event: PointerEvent) {
  const button = (event.target as Element).closest<HTMLElement>(".gloss, .bar a");
  if (!button) return;
  const box = button.getBoundingClientRect();
  button.style.setProperty("--x", `${event.clientX - box.left}px`);
  button.style.setProperty("--y", `${event.clientY - box.top}px`);
}

function Layout() {
  const motion = useStill();
  const c = useCopy();
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0); // returns a promise in recent browsers: it must not reach React
  }, [pathname]);
  return (
    <div className="site" data-still={motion.still || undefined} onPointerMove={followPointer}>
      <div className="frame">
        <header>
          <Strip motion={motion} />
          <Banner still={motion.still} />
          <Bar />
          <p className="ticker">
            <strong>{c.news.label}</strong>
            <span>{c.news.text}</span>
            <Link to="/profile">{c.news.link}</Link>
          </p>
        </header>
        <div className="columns">
          {/* A new page is a new element, so that it makes its entrance */}
          <main key={pathname}>
            <Outlet />
          </main>
          <aside>
            <Corner />
            {pathname !== "/status" && <Counter />}
            <Explore />
            <Jokes />
          </aside>
        </div>
        <Footer />
      </div>
    </div>
  );
}

export function MissingPage() {
  const { missing } = useCopy();
  useTitle(missing.title);
  return (
    <Module title="404">
      <div className="missing">
        <img src="/art/think.webp" alt="" width="140" height="140" />
        <div>
          <h1>{missing.title}</h1>
          <p>{missing.text}</p>
          <Link className="gloss" to="/">
            {missing.back}
          </Link>
        </div>
      </div>
    </Module>
  );
}

export default function Site() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="features" element={<FeaturesPage />} />
        <Route path="features/:id" element={<FeaturePage missing={<MissingPage />} />} />
        <Route path="commands" element={<CommandsPage />} />
        <Route path="status" element={<StatusPage />} />
        <Route path="community" element={<CommunityPage />} />
        <Route path="bot-policies" element={<PolicyPage name="bot-policies" />} />
        <Route path="user-responsibilities" element={<PolicyPage name="user-responsibilities" />} />
        {/* Addresses of the previous website */}
        <Route path="socials" element={<Navigate to="/community" replace />} />
        <Route path="wishlist" element={<Navigate to="/" replace />} />
        <Route path="*" element={<MissingPage />} />
      </Route>
    </Routes>
  );
}
