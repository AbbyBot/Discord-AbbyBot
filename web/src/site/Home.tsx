import { ChevronRight } from "lucide-react";
import { Link } from "react-router";

import type { FeatureId } from "./copy";
import { useCopy, useTitle } from "./hooks";
import { FeatureCard, FeatureShots, Module } from "./parts";

const FEATURED: FeatureId = "dashboard";
const MORE: FeatureId[] = ["birthdays", "games", "moderation"];

export function HomePage() {
  const c = useCopy();
  const featured = c.feature[FEATURED];
  useTitle(null);
  return (
    <>
      <div className="page-head">
        <h1>{c.home.title}</h1>
        <p>{c.home.text}</p>
      </div>
      <Module title={`${c.home.featured}: ${featured.title}`}>
        <FeatureShots id={FEATURED} />
        <div className="featured">
          <p>{featured.text}</p>
          <Link className="gloss" to={`/features/${FEATURED}`}>
            {c.home.see}
            <ChevronRight size={17} />
          </Link>
        </div>
      </Module>
      <Module
        title={c.home.more}
        link={
          <Link to="/features">
            {c.home.all}
            <ChevronRight size={15} />
          </Link>
        }
      >
        <div className="cards">
          {MORE.map((id) => (
            <FeatureCard key={id} id={id} />
          ))}
        </div>
      </Module>
    </>
  );
}
