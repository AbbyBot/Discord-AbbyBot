import { useI18n } from "../i18n";
import { Module, PageHead } from "./parts";
import { policies } from "./policies";

export function PolicyPage({ name }: { name: "bot-policies" | "user-responsibilities" }) {
  const document = policies[useI18n().locale][name];
  return (
    <>
      <PageHead title={document.title} text={document.intro} />
      {document.sections.map(([title, points]) => (
        <Module key={title} title={title}>
          <ul className="points">
            {points.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        </Module>
      ))}
    </>
  );
}
