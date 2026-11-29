import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Navigate, useLocation } from "react-router-dom";
import {
  Menu,
  Pin,
  PinOff,
  LogOut,
  PanelLeftClose,
  UserRound,
} from "lucide-react";
import { useSession, logout } from "../services/session";
import { useResource } from "../services/client";
import type { Profile, Farm } from "../services/models";
import { useLang } from "../locales";
import { FieldContext } from "./FieldContext";
import { Mark } from "./Brand";
import Language from "./Language";
import { allowed, navigation, aiEnginePages, sidebarHidden } from "./routes";
import { QueryState, Notice } from "./FieldUI";
import Tour from "./Tour";
import "../styles/workspace.css";
const Overview = lazy(() => import("../pages/Overview")),
  Tools = lazy(() => import("../pages/FieldTools")),
  Planner = lazy(() => import("../pages/Planner")),
  Copilot = lazy(() => import("../pages/Copilot"));
export default function Workspace() {
  const { user, pending } = useSession(),
    { pathname } = useLocation(),
    { t } = useLang(),
    me = useResource<Profile>(user ? "/me" : null),
    farms = useResource<Farm[]>(
      me.data && me.data.role !== "government" ? "/farms" : null,
    );
  if (pending) return <Notice>{t("Loading…")}</Notice>;
  if (!user) return <Navigate to="/login" replace state={{ from: pathname }} />;
  if (!me.data || (!farms.data && me.data.role !== "government"))
    return (
      <div className="auth-wait">
        <Mark />
        <h1>maḥṣūl</h1>
        <QueryState q={me.data ? farms : me} />
        <Language />
        <button onClick={() => void logout()}>{t("Log out")}</button>
      </div>
    );
  return <Shell key={user.uid} profile={me.data} farms={farms.data || []} />;
}
function Shell({ profile, farms }: { profile: Profile; farms: Farm[] }) {
  const { pathname } = useLocation(),
    page = pathname.slice(1),
    { t } = useLang(),
    [selection, setSelection] = useState(""),
    farm = farms.find((f) => f.id === selection) || farms[0],
    [pin, setPin] = useState(false),
    [drawer, setDrawer] = useState(false),
    [guided, setGuided] = useState(false),
    rail = useRef<HTMLElement>(null);
  const pages = navigation.filter(([p]) =>
      allowed(profile.role, p, farms.length),
    ),
    item = pages.find(([p]) => p === page),
    links = pages.map((p) => p[0]);
  const alerts = useResource<{ status: string }[]>(
    farm ? "/alerts?farm_id=" + encodeURIComponent(farm.id) : null,
  );
  useEffect(() => {
    setDrawer(false);
    if (
      document.activeElement instanceof HTMLElement &&
      rail.current?.contains(document.activeElement)
    )
      document.activeElement.blur();
  }, [page]);
  useEffect(() => {
    if (!drawer) return;
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") setDrawer(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [drawer]);
  if (page === "onboarding") return <Navigate to="/farms" replace />;
  if (page === "dashboard" && profile.role === "government")
    return <Navigate to="/govsight" replace />;
  if (!item)
    return (
      <div className="auth-wait">
        <Notice>{t("Access is restricted.")}</Notice>
        <Link to="/">{t("Field journal")}</Link>
      </div>
    );
  return (
    <FieldContext.Provider
      value={{ profile, farms, farm, selectFarm: setSelection }}
    >
      <div className="field-app">
        <a className="skip" href="#field-main">
          {t("Dashboard")}
        </a>
        {drawer && (
          <button
            className="drawer-shade"
            onClick={() => setDrawer(false)}
            aria-label={t("Close")}
          />
        )}
        <aside
          ref={rail}
          aria-label={t("Navigation")}
          className={
            "field-rail " +
            (pin ? "pinned " : "") +
            (drawer ? "drawer " : "") +
            (guided ? "guided" : "")
          }
        >
          <div className="rail-brand">
            <Link to="/" aria-label="maḥṣūl">
              <Mark />
              <b>maḥṣūl</b>
            </Link>
            <button
              onClick={() => {
                setDrawer(false);
                setPin(!pin);
              }}
              aria-label={t("Pin sidebar")}
              aria-pressed={pin}
            >
              {pin ? <PinOff size={15} /> : <Pin size={15} />}
            </button>
          </div>
          <nav>
            {pages
              .filter(([path]) => !sidebarHidden.has(path))
              .map(([path, label, Icon]) => {
                const displayLabel = path === "geosense" ? "AI Engines" : label;
                const isAiActive =
                  path === "geosense" &&
                  (aiEnginePages as readonly string[]).includes(page);
                return (
                  <NavLink
                    data-guide={path}
                    title={t(displayLabel)}
                    key={path}
                    to={"/" + path}
                    className={({ isActive }) =>
                      (isActive || isAiActive ? "active " : "") +
                      (["geosense", "roi", "community", "alerts"].includes(path)
                        ? "group-start"
                        : "")
                    }
                  >
                    <Icon size={19} />
                    <span>{t(displayLabel)}</span>
                    {path === "alerts" &&
                      alerts.data?.some((a) => a.status === "active") && <i />}
                  </NavLink>
                );
              })}
          </nav>
          <div className="rail-profile">
            <Link to="/settings">
              <UserRound size={20} />
              <span>{profile.full_name || profile.email}</span>
            </Link>
            <button onClick={() => void logout()} aria-label={t("Log out")}>
              <LogOut size={15} />
            </button>
          </div>
        </aside>
        <main id="field-main" className="field-main">
          <header className="field-top">
            <div>
              <button
                className="rail-toggle"
                onClick={() => {
                  if (matchMedia("(max-width:760px)").matches)
                    setDrawer(!drawer);
                  else setPin(!pin);
                }}
                aria-label={t("Navigation")}
              >
                {pin ? <PanelLeftClose /> : <Menu />}
              </button>
              <span>maḥṣūl</span>
              <i /> <b>{t(item[1])}</b>
            </div>
            <div>
              {farms.length > 0 && (
                <select
                  aria-label={t("Farm")}
                  value={farm?.id}
                  onChange={(e) => setSelection(e.target.value)}
                >
                  {farms.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name}
                    </option>
                  ))}
                </select>
              )}
              <Language />
            </div>
          </header>
          <div className="field-content" key={page + (farm?.id || "")}>
            <Suspense fallback={<Notice>{t("Loading…")}</Notice>}>
              {["dashboard", "hydrotwin"].includes(page) ? (
                <Overview />
              ) : page === "copilot" ? (
                <Copilot />
              ) : page === "roi" ? (
                <Planner />
              ) : (
                <Tools page={page} />
              )}
            </Suspense>
          </div>
        </main>
        <Tour
          profile={profile}
          available={links}
          page={page}
          onRail={setGuided}
        />
      </div>
    </FieldContext.Provider>
  );
}

import "../styles/glass.css";
