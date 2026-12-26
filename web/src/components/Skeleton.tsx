import type { ReactNode } from "react";
import { Link } from "react-router";

import { useI18n } from "../i18n";

/** Grey shapes where the content will be. Sizes match the real thing, so nothing jumps. */
function Bone({ w, h, round }: { w?: string; h: string; round?: boolean }) {
  return <span className="bone" style={{ width: w, height: h, borderRadius: round ? "50%" : undefined }} />;
}

function Bones({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div role="status">
      <span className="visually-hidden">{t("common.loading")}</span>
      <div className="skeleton" aria-hidden="true">
        {children}
      </div>
    </div>
  );
}

const times = (count: number, render: (index: number) => ReactNode) =>
  Array.from({ length: count }, (_, index) => render(index));

export function ServersSkeleton() {
  return (
    <Bones>
      <div className="section-heading">
        <Bone w="13rem" h="2.1rem" />
        <Bone w="min(24rem, 90%)" h="1.5rem" />
      </div>
      <Bone w="7rem" h="1.5rem" />
      <div className="guild-cards">
        {times(4, (index) => (
          <div key={index} className="guild-card">
            <div className="guild-banner" />
            <Bone w="3.75rem" h="3.75rem" />
            <Bone w="70%" h="1.35rem" />
            <Bone w="85%" h="1.3rem" />
            <Bone h="2.5rem" />
          </div>
        ))}
      </div>
    </Bones>
  );
}

function OverviewSkeleton() {
  return (
    <Bones>
      <div className="hero">
        <Bone w="3.5rem" h="3.5rem" />
        <Bone w="min(16rem, 60%)" h="2.1rem" />
      </div>
      <div className="stats">
        {times(3, (index) => (
          <div key={index}>
            <Bone w="60%" h="1.3rem" />
            <Bone w="40%" h="2.1rem" />
          </div>
        ))}
      </div>
      <Bone w="min(22rem, 90%)" h="1.5rem" />
      <Bone w="6rem" h="1.5rem" />
      <div className="bone-rows">
        {times(5, (index) => (
          <div key={index}>
            <Bone w="1.25rem" h="1.25rem" round />
            <div>
              <Bone w="30%" h="1.4rem" />
              <Bone w="55%" h="1.2rem" />
            </div>
          </div>
        ))}
      </div>
    </Bones>
  );
}

function PanelBones() {
  return (
    <>
      {times(3, (index) => (
        <div key={index} className="panel bone-panel">
          <Bone w="1.25rem" h="1.25rem" round />
          <div>
            <Bone w="35%" h="1.4rem" />
            <Bone w="60%" h="1.2rem" />
          </div>
          <Bone w="2.75rem" h="1.6rem" />
        </div>
      ))}
    </>
  );
}

export function RowsSkeleton() {
  return (
    <Bones>
      <PanelBones />
    </Bones>
  );
}

export function GuildSkeleton({ overview }: { overview: boolean }) {
  if (overview) return <OverviewSkeleton />;
  return (
    <Bones>
      <div className="section-heading">
        <Bone w="11rem" h="2.1rem" />
        <Bone w="min(22rem, 90%)" h="1.5rem" />
      </div>
      <PanelBones />
    </Bones>
  );
}

/** The whole page, before knowing who is signed in. */
export function PageSkeleton({ nav, children }: { nav?: ReactNode; children: ReactNode }) {
  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/servers" className="brand">
            <img src="/abby.png" alt="" />
            <span>AbbyBot</span>
          </Link>
          {nav && (
            <div className="switcher skeleton" aria-hidden="true">
              <Bone h="2.6rem" />
            </div>
          )}
          <div className="user-menu bone-user skeleton" aria-hidden="true">
            <Bone w="2rem" h="2rem" round />
            <span className="user-names">
              <Bone w="6rem" h="1.25rem" />
            </span>
          </div>
        </div>
      </header>
      <div className="page" data-nav={nav ? true : undefined}>
        {nav}
        <main>{children}</main>
      </div>
    </>
  );
}
