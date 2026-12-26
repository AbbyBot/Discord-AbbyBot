import { useCopy } from "./hooks";
import { COMMUNITY_INVITE, EMAIL, GITHUB, INSTAGRAM, TEAM } from "./links";
import { Module, PageHead } from "./parts";

export function CommunityPage() {
  const { community: c } = useCopy();
  const links = [
    { name: "Discord", url: COMMUNITY_INVITE, text: c.links.discord },
    { name: "GitHub", url: GITHUB, text: c.links.github },
    { name: "Instagram", url: INSTAGRAM, text: c.links.instagram },
    { name: EMAIL, url: `mailto:${EMAIL}`, text: c.links.mail },
  ].filter((link) => link.url);
  return (
    <>
      <PageHead title={c.title} text={c.text} />
      <Module title={c.character}>
        <div className="character">
          <img src="/art/explorer.webp" alt="" width="170" height="170" />
          <p>{c.story}</p>
        </div>
      </Module>
      <Module title={c.team}>
        <ul className="team">
          {TEAM.map((person, index) => (
            <li key={person.name}>
              <img src={person.image} alt="" width="72" height="72" />
              <div>
                <a href={person.url}>{person.name}</a>
                <p>{c.roles[index]}</p>
              </div>
            </li>
          ))}
        </ul>
      </Module>
      <Module title={c.follow}>
        <ul className="follow">
          {links.map((link) => (
            <li key={link.name}>
              <a href={link.url}>{link.name}</a>
              <p>{link.text}</p>
            </li>
          ))}
        </ul>
      </Module>
    </>
  );
}
