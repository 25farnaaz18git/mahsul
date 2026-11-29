import { lazy, Suspense, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  useLocation,
  Link,
} from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "framer-motion";
import "@fontsource-variable/manrope/wght.css";
import "@fontsource-variable/inter/wght.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource-variable/noto-sans-arabic/wght.css";
import "@fontsource-variable/noto-sans-devanagari/wght.css";
import "./styles/base.css";
import "./styles/field.css";
import { useLang } from "./locales";
import { SessionProvider } from "./services/session";
import Landing from "./pages/Landing";
import { navigation } from "./components/routes";
const Workspace = lazy(() => import("./components/Workspace")),
  Auth = lazy(() => import("./pages/Auth"));
const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false, staleTime: 20000 },
  },
});
function App() {
  const { pathname } = useLocation(),
    { t, lang } = useLang();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  useEffect(() => {
    document.title =
      "maá¸¥á¹£Å«l Â· " +
      t(
        navigation.find(([p]) => "/" + p === pathname)?.[1] ||
          (pathname === "/login"
            ? "Log in"
            : pathname === "/register"
              ? "Create account"
              : "Grow beyond limits."),
      );
  }, [pathname, lang, t]);
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      {["login", "register"].map((p) => (
        <Route key={p} path={p} element={<Auth key={p} />} />
      ))}
      {[...navigation.map((n) => n[0]), "onboarding"].map((p) => (
        <Route key={p} path={p} element={<Workspace />} />
      ))}
      <Route
        path="*"
        element={
          <div className="route-loading">
            <Link to="/">{t("Back to field journal")} â†—</Link>
          </div>
        }
      />
    </Routes>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <SessionProvider>
      <MotionConfig reducedMotion="user">
        <BrowserRouter>
          <Suspense fallback={null}>
            <App />
          </Suspense>
        </BrowserRouter>
      </MotionConfig>
    </SessionProvider>
  </QueryClientProvider>,
);
