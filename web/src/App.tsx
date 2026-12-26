import { lazy, Suspense } from "react";
import { useLocation } from "react-router";

// Two applications: visitors of the website do not download the dashboard, nor the other way round.
const Dashboard = lazy(() => import("./Dashboard"));
const Site = lazy(() => import("./site/Site"));

const DASHBOARD = new Set(["login", "profile", "servers"]);

export function App() {
  const [, first = ""] = useLocation().pathname.split("/");
  return <Suspense fallback={null}>{DASHBOARD.has(first) ? <Dashboard /> : <Site />}</Suspense>;
}
