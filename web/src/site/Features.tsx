import { ChevronRight, LayoutDashboard } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router";

import { CommandList, commandsNamed } from "./Commands";
import { FEATURE_INFO, FEATURES, type FeatureGroup, type FeatureId } from "./copy";
import { useCopy } from "./hooks";
import { FeatureCard, FeatureShots, Module, PageHead } from "./parts";

const GROUPS: FeatureGroup[] = ["community", "fun", "admin"];

export function FeaturesPage() {
  const { features: c, feature } = useCopy();
  const [params, setParams] = useSearchParams();
  const group = params.get("group");
  const shown = FEATURES.filter((id) => !group || FEATURE_INFO[id].group === group);
  const filter = (value: FeatureGroup | null, label: string) => (
    <button
      key={label}
      type="button"
      className="gloss grey"
      aria-pressed={group === value}
      onClick={() => setParams(value ? { group: value } : {}, { replace: true })}
    >
      {label} ({FEATURES.filter((id) => !value || FEATURE_INFO[id].group === value).length})
    </button>
  );
  return (
    <>
      <PageHead title={c.title} text={c.text} />
      <Module title={c.filter}>
        <div className="filters">
          {filter(null, c.every)}
          {GROUPS.map((value) => filter(value, c.groups[value]))}
        </div>
      </Module>
      {shown.map((id) => (
        <article key={id} className="feature-row">
          <FeatureShots id={id} thumb />
          <div>
            <small>{c.groups[FEATURE_INFO[id].group]}</small>
            <h2>
              <Link to={`/features/${id}`}>{feature[id].title}</Link>
            </h2>
            <p>{feature[id].text}</p>
            <Link className="gloss" to={`/features/${id}`} aria-label={`${c.details}: ${feature[id].title}`}>
              {c.details}
              <ChevronRight size={17} />
            </Link>
          </div>
        </article>
      ))}
    </>
  );
}

const isFeature = (id: string): id is FeatureId => (FEATURES as readonly string[]).includes(id);

/** The next ones of the same group, then the rest. */
function relatedTo(id: FeatureId): FeatureId[] {
  const others = FEATURES.filter((other) => other !== id);
  const same = (other: FeatureId) => FEATURE_INFO[other].group === FEATURE_INFO[id].group;
  return [...others.filter(same), ...others.filter((other) => !same(other))].slice(0, 3);
}

export function FeaturePage({ missing }: { missing: ReactNode }) {
  const { id = "" } = useParams();
  return isFeature(id) ? <Feature key={id} id={id} /> : missing;
}

function Feature({ id }: { id: FeatureId }) {
  const { features: c, feature, nav } = useCopy();
  const { title, text, about, steps } = feature[id];
  const commands = commandsNamed(FEATURE_INFO[id].commands);
  return (
    <>
      <PageHead title={title} text={text} parent={{ to: "/features", label: nav.features }} />
      <div className="shots" data-many={["moderation", "logs"].includes(id) || undefined}>
        <FeatureShots id={id} />
      </div>
      <Module title={c.about}>
        {about.map((paragraph) => (
          <p key={paragraph}>{paragraph}</p>
        ))}
      </Module>
      <Module title={c.start}>
        {steps.length > 1 ? (
          <ol className="steps">
            {steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        ) : (
          <p>{steps[0]}</p>
        )}
        {steps.length > 1 && (
          <Link className="gloss" to="/servers">
            <LayoutDashboard size={17} />
            {c.next}
          </Link>
        )}
      </Module>
      {commands.length > 0 && (
        <Module title={c.commands}>
          <CommandList commands={commands} />
        </Module>
      )}
      <Module title={c.related}>
        <div className="cards">
          {relatedTo(id).map((other) => (
            <FeatureCard key={other} id={other} />
          ))}
        </div>
      </Module>
    </>
  );
}
