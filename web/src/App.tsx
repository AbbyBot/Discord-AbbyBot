import { lazy, Suspense } from "react";
import { useLocation } from "react-router";

// Separate applications: visitors of the website do not download the dashboard, nor the other way
// round. The internal panel is only for the people who run AbbyBot.
const Dashboard = lazy(() => import("./Dashboard"));
const Admin = lazy(() => import("./admin/Admin"));
const Site = lazy(() => import("./site/Site"));

const DASHBOARD = new Set(["login", "profile", "servers"]);

export function App() {
  const [, first = ""] = useLocation().pathname.split("/");
  return (
    <Suspense fallback={null}>
      {DASHBOARD.has(first) ? <Dashboard /> : first === "admin" ? <Admin /> : <Site />}
    </Suspense>
  );
}
