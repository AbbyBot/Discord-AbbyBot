import { type ReactNode, useId } from "react";
import { Link } from "react-router";

import { Chat, PanelCapture } from "./captures";
import { FEATURE_INFO, type FeatureId } from "./copy";
import { useCopy, useTitle } from "./hooks";

/** The box everything in this website is made of. */
export function Module({
  title,
  link,
  children,
}: {
  title: string;
  link?: ReactNode;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section className="module" aria-labelledby={id}>
      <header>
        <h2 id={id}>{title}</h2>
        {link}
      </header>
      <div className="module-body">{children}</div>
    </section>
  );
}

/** Where the visitor is, the title of the page and a line about it. */
export function PageHead({
  title,
  text,
  parent,
}: {
  title: string;
  text: string;
  parent?: { to: string; label: string };
}) {
  const { nav } = useCopy();
  useTitle(title);
  return (
    <div className="page-head">
      <nav className="crumbs" aria-label={nav.you}>
        <Link to="/">{nav.home}</Link>
        {parent && <Link to={parent.to}>{parent.label}</Link>}
        <span aria-current="page">{title}</span>
      </nav>
      <h1>{title}</h1>
      <p>{text}</p>
    </div>
  );
}

/** The picture of a feature: all of it, or just a thumbnail. */
export function FeatureShots({ id, thumb }: { id: FeatureId; thumb?: boolean }) {
  const c = useCopy();
  if (id === "dashboard") {
    return (
      <div className="wide-shot">
        <PanelCapture copy={c.dashboard} app={c.app} thumb={thumb} />
      </div>
    );
  }
  const shots = thumb ? c.shots[id].slice(0, 1) : c.shots[id];
  return shots.map((shot) => <Chat key={shot.channel} {...shot} app={c.app} thumb={thumb} play={!thumb} />);
}

/** A feature with its thumbnail on top. */
export function FeatureCard({ id }: { id: FeatureId }) {
  const c = useCopy();
  return (
    <article className="feature-card">
      <Link to={`/features/${id}`}>
        <FeatureShots id={id} thumb />
        <strong>{c.feature[id].title}</strong>
      </Link>
      <small>{c.features.groups[FEATURE_INFO[id].group]}</small>
      <p>{c.feature[id].text}</p>
    </article>
  );
}
