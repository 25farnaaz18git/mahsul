import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import {
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  GoogleAuthProvider,
  signInWithPopup,
  sendPasswordResetEmail,
} from "firebase/auth";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import { Brand } from "../components/Brand";
import Language from "../components/Language";
import { useLang } from "../locales";
import { auth, useSession } from "../services/session";
import "../styles/workspace.css";
export default function Auth() {
  const location = useLocation(),
    reg = location.pathname === "/register",
    { user, pending } = useSession(),
    { t, lang } = useLang(),
    [reset, setReset] = useState(false),
    [busy, setBusy] = useState(false),
    [note, setNote] = useState(""),
    [googleCode, setGoogleCode] = useState("");
  const destination = location.state?.from || new URLSearchParams(location.search).get("next");
  const switchHost = !pending && !user && window.location.hostname === "127.0.0.1" &&
    auth?.app.options.projectId === "mahsul-d3f9d";
  useEffect(() => {
    if (!switchHost) return;
    const url = new URL(window.location.href);
    url.hostname = "localhost";
    if (typeof destination === "string" && /^\/[a-z]+$/.test(destination)) url.searchParams.set("next", destination);
    window.location.replace(url.href);
  }, [switchHost, destination]);
  if (switchHost || pending) return null;
  if (user)
    return (
      <Navigate
        replace
        to={
          typeof destination === "string" && /^\/[a-z]+$/.test(destination)
            ? destination
            : "/dashboard"
        }
      />
    );
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!auth || busy) return;
    auth.languageCode = lang;
    setGoogleCode("");
    const f = new FormData(e.currentTarget),
      email = String(f.get("email")).trim(),
      password = String(f.get("password") || "");
    setBusy(true);
    setNote("");
    try {
      if (reset) {
        await sendPasswordResetEmail(auth, email);
        setNote("Check your email for recovery instructions.");
      } else if (reg)
        await createUserWithEmailAndPassword(auth, email, password);
      else await signInWithEmailAndPassword(auth, email, password);
    } catch (e) {
      const code = (e as { code?: string }).code;
      setNote(
        code === "auth/weak-password"
          ? "Choose a stronger password."
          : code === "auth/network-request-failed"
            ? "Service unavailable. Check your connection and retry."
            : "Sign-in failed. Check your account details.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function google() {
    if (!auth || busy) return;
    auth.languageCode = lang;
    setBusy(true);
    setGoogleCode("");
    setNote("");
    try {
      await signInWithPopup(auth, new GoogleAuthProvider());
    } catch (error) {
      const code = (error as {code?: string})?.code || "";
      const reasons: Record<string,string> = {
        "auth/unauthorized-domain": "Add this hostname to Firebase Authentication’s authorized domains.",
        "auth/operation-not-allowed": "Enable Google in Firebase Authentication’s sign-in providers.",
        "auth/popup-blocked": "Allow pop-ups for this site, then choose Continue with Google.",
        "auth/popup-closed-by-user": "The Google window closed before sign-in finished. Open it again and select your account.",
        "auth/cancelled-popup-request": "Another sign-in window was opened. Use the most recent window.",
        "auth/network-request-failed": "Could not reach Firebase. Check the connection and try again.",
        "auth/web-storage-unsupported": "Allow browser storage or open this page in a regular browser window."
      };
      setGoogleCode(code);
      setNote(reasons[code] || "Google sign-in failed. Check the error code below.");

    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="entry-layout" data-theme="light">
      <div className="entry-art">
        <img src="/images/desert-greenhouse.webp" alt="" />
        <Brand />
        <div>
          <small>maḥṣūl</small>
          <h2>{t("Grow beyond limits.")}</h2>
        </div>
      </div>
      <div className="entry-content">
        <div className="auth-top">
          <Link className="text-button" to="/">
            <ArrowLeft size={15} />
            {t("Field journal")}
          </Link>
          <Language />
        </div>
        <div className="entry-form">
          <div className="app-kicker">
            <i />
            maḥṣūl
          </div>
          <h1>
            {t(
              reset
                ? "Password recovery"
                : reg
                  ? "Create account"
                  : "Welcome back.",
            )}
          </h1>
          <p>
            {t(
              reg
                ? "Start your farm record."
                : "Sign in to your farm workspace.",
            )}
          </p>
          <form onSubmit={submit}>
            <label className="field">
              {t("Email address")}
              <input
                autoComplete="email"
                name="email"
                type="email"
                required
                dir="ltr"
              />
            </label>
            {!reset && (
              <label className="field">
                {t("Password")}
                <input
                  name="password"
                  type="password"
                  minLength={reg ? 6 : 1}
                  autoComplete={reg ? "new-password" : "current-password"}
                  required
                />
              </label>
            )}
            <button className="forest-button" disabled={!auth || busy}>
              {t(
                busy
                  ? "Loading…"
                  : reset
                    ? "Send recovery email"
                    : reg
                      ? "Create account"
                      : "Log in",
              )}
              <ArrowUpRight size={16} />
            </button>
          </form>
          {!auth && (
            <p className="field-notice" role="status">
              {t("Sign-in is waiting for the Firebase web app configuration.")}
            </p>
          )}
          {!reset && (
            <button
              className="quiet-button"
              disabled={busy || !auth}
              onClick={google}
            >
              {t("Continue with Google")}
            </button>
          )}
          <div className="auth-links">
            <button
              onClick={() => {
                setGoogleCode("");
                setReset(!reset);
                setNote("");
              }}
            >
              {t(reset ? "Log in" : "Forgot password?")}
            </button>
            <Link to={reg ? "/login" : "/register"} state={location.state}>
              {t(reg ? "Log in" : "Create account")}
            </Link>
          </div>
          <div role="status"><p>{t(note)}</p>{googleCode && <small dir="ltr">{googleCode}{googleCode==="auth/unauthorized-domain" && " · "+window.location.hostname}</small>}</div>
        </div>
      </div>
    </div>
  );
}
