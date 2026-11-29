import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { Volume2, VolumeX, RotateCcw, X } from "lucide-react";
import { useLang } from "../locales";
import type { Profile } from "../services/models";
import { request, useResource } from "../services/client";
import { navigation } from "./routes";
const steps = [
  [
    "welcome",
    "Welcome to maḥṣūl",
    "I’m Mazra. I can show you how to follow your crops and reduce water and nutrient waste.",
    "wave",
  ],
  [
    "overview",
    "Farm overview",
    "Review crop health, the latest readings and their sources. Empty readings show where observations are needed.",
    "plant",
  ],
  [
    "farms",
    "Farm management",
    "Register your farm, select a growing system and start a crop cycle.",
    "tablet",
  ],
  [
    "geosense",
    "GeoSense AI",
    "Explore regional climate, water chemistry and air quality around your farm.",
    "left",
  ],
  [
    "growthsense",
    "GrowthSense AI",
    "Compare crop and growth-stage requirements with published growing ranges.",
    "up",
  ],
  [
    "cropguard",
    "CropGuard AI",
    "Review unusual conditions and the evidence behind each warning.",
    "concern",
  ],
  [
    "yield",
    "YieldSense AI",
    "Review biomass estimates alongside their required inputs and limitations.",
    "think",
  ],
  [
    "optimizer",
    "AquaOptimizer",
    "Evaluate water and nutrient use against your budget.",
    "down",
  ],
  [
    "farmlab",
    "FarmLab",
    "Try growing scenarios before changing conditions on your farm.",
    "explain",
  ],
  [
    "portfolio",
    "Farm portfolio",
    "Compare the farms your account can access.",
    "tablet",
  ],
  [
    "govsight",
    "GovSight",
    "Explore regional reference data and its geographical coverage.",
    "tablet",
  ],
  [
    "copilot",
    "AgriCopilot",
    "Ask a question in your language. You can review a voice transcript before sending it.",
    "right",
  ],
  [
    "datasets",
    "Data entry",
    "Record measurements or review a CSV import before confirming it.",
    "tablet",
  ],
  [
    "alerts",
    "Alerts and settings",
    "Review active warnings. Open Settings to manage your profile and language.",
    "explain",
  ],
  [
    "finish",
    "Ready to grow",
    "You can reopen Mazra any time for help on this page.",
    "celebrate",
  ],
] as const;
export default function Tour({
  profile,
  available,
  page,
  onRail,
}: {
  profile: Profile;
  available: readonly string[];
  page: string;
  onRail: (val: boolean) => void;
}) {
  const { t, lang } = useLang(),
    go = useNavigate(),
    key = "mahsul.tour." + profile.id + "." + profile.role,
    seq = steps.filter(
      ([k]) =>
        ["welcome", "finish"].includes(k) ||
        (k === "overview"
          ? available.includes("farms")
          : available.includes(k)),
    ),
    [index, setIndex] = useState<number | null>(() =>
      localStorage.getItem(key) ? null : 0,
    ),
    [menu, setMenu] = useState(false),
    [context, setContext] = useState(false),
    [muted, mute] = useState(
      () => localStorage.getItem(key + ".muted") !== "false",
    ),
    [voiceError, setVoiceError] = useState(false),
    [rect, setRect] = useState<DOMRect | null>(null),
    [size, setSize] = useState({ width: 330, height: 270 }),
    bubble = useRef<HTMLDivElement>(null),
    cache = useRef(new Map<string, Blob>()),
    stop = useRef<() => void>(() => {}),
    [repeats, replay] = useState(0),
    reduce = useReducedMotion(),
    service = useResource<{ voice_enabled: boolean }>(
      index === null ? null : "/voice/status",
    ),
    mascot = useResource<{
      scripts?: Record<string, { key: string; text: string }>;
    }>(
      index === null
        ? null
        : "/voice/mascot/scripts?language=" + encodeURIComponent(lang),
    );
  const mascotKeyMap: Record<string, string> = {
    yield: "yieldsense",
    optimizer: "aquaoptimizer",
    copilot: "agri_copilot",
    overview: "farm_setup",
  };
  const current = index === null ? null : seq[index],
    anchor = current?.[0],
    scriptKey = anchor ? mascotKeyMap[anchor] || anchor : "",
    line = current
      ? mascot.data?.scripts?.[scriptKey]?.text || t(current[2])
      : "",
    inRail = !!anchor && !["welcome", "finish", "overview"].includes(anchor);
  const finish = () => {
    localStorage.setItem(key, "done");
    setIndex(null);
    setMenu(false);
  };
  useLayoutEffect(() => {
    onRail(inRail);
    return () => onRail(false);
  }, [inRail, onRail]);
  useLayoutEffect(() => {
    if (!anchor || ["welcome", "finish"].includes(anchor)) {
      setRect(null);
      return;
    }
    const target =
      document.querySelector<HTMLElement>('[data-guide="' + anchor + '"]') ||
      document.querySelector<HTMLElement>('[data-guide="dashboard"]');
    if (!target) {
      setRect(null);
      return;
    }
    target.scrollIntoView({
      block: "nearest",
      inline: "nearest",
      behavior: "instant",
    });
    let frame = 0;
    const measure = () => {
      const r = target.getBoundingClientRect();
      setRect(r);
    };
    measure();
    const watcher = new ResizeObserver(measure);
    watcher.observe(target);
    const raf = () => {
      frame = requestAnimationFrame(measure);
    };
    target.addEventListener("transitionend", raf);
    window.addEventListener("resize", measure);
    document.addEventListener("scroll", measure, true);
    const next = () =>
      setIndex((i) => (i === null ? null : Math.min(seq.length - 1, i + 1)));
    if (inRail) target.addEventListener("click", next);
    return () => {
      watcher.disconnect();
      target.removeEventListener("click", next);
      target.removeEventListener("transitionend", raf);
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", measure);
      document.removeEventListener("scroll", measure, true);
    };
  }, [anchor, inRail, seq.length]);
  useLayoutEffect(() => {
    if (!bubble.current) return;
    const ob = new ResizeObserver(([entry]) => {
      const r = entry.target.getBoundingClientRect();
      setSize({ width: r.width, height: r.height });
    });
    ob.observe(bubble.current);
    return () => ob.disconnect();
  }, [index === null]);
  useEffect(() => {
    setVoiceError(false);
    if (!current || muted || !service.data?.voice_enabled) return;
    const ac = new AbortController();
    let audio: HTMLAudioElement | undefined,
      url = "";
    stop.current = () => {
      ac.abort();
      audio?.pause();
      if (typeof window !== "undefined" && "speechSynthesis" in window)
        window.speechSynthesis.cancel();
      if (url) {
        URL.revokeObjectURL(url);
        url = "";
      }
    };
    window.dispatchEvent(new Event("mahsul-tour-audio"));
    const silence=()=>stop.current();
    window.addEventListener("mahsul-copilot-audio",silence);
    const id = lang + current[0];
    async function speak() {
      try {
        let b = cache.current.get(id);
        if (!b) {
          b = await request<Blob>("/voice/synthesize", {
            method: "POST",
            data: { text: line, language: lang, cacheable: true },
            binary: true,
            signal: ac.signal,
          });
          if (ac.signal.aborted) return;
          cache.current.set(id, b);
        }
        url = URL.createObjectURL(b);
        audio = new Audio(url);
        audio.onended = () => { if(url){URL.revokeObjectURL(url);url="";} };
        await audio.play();
      } catch {
        if (!ac.signal.aborted) {
          if (typeof window !== "undefined" && "speechSynthesis" in window && line) {
            window.speechSynthesis.cancel();
            const u = new SpeechSynthesisUtterance(line);
            u.lang = lang === "ar" ? "ar-SA" : lang === "hi" ? "hi-IN" : "en-US";
            window.speechSynthesis.speak(u);
          } else {
            setVoiceError(true);
          }
        }
      }
    }
    void speak();
    return () => { window.removeEventListener("mahsul-copilot-audio",silence); stop.current(); };
  }, [anchor, line, lang, muted, repeats, service.data?.voice_enabled]);
  const toggleMute = useCallback(() => {
    mute((v) => {
      localStorage.setItem(key + ".muted", String(!v));
      return !v;
    });
  }, [key]);
  const contextual =
    steps.find(([id]) => id === page) ||
    (page === "dashboard" ? steps[1] : undefined);
  if (!current || index === null)
    return (
      <div className="mazra-widget">
        {menu && (
          <div className="assistant-menu glass">
            <header>
              <b>{t("Mazra")}</b>
              <button aria-label={t("Close")} onClick={() => setMenu(false)}>
                <X size={16} />
              </button>
            </header>
            <button onClick={() => setContext(!context)}>
              {t("Explain this page")}
            </button>
            {context && (
              <p>
                {t(
                  contextual?.[2] ||
                    navigation.find((n) => n[0] === page)?.[1] ||
                    "Dashboard",
                )}
              </p>
            )}
            <button
              onClick={() => {
                setMenu(false);
                setIndex(0);
                go("/dashboard");
              }}
            >
              {t("Restart tour")}
            </button>
            {available.includes("copilot") && (
              <Link onClick={() => setMenu(false)} to="/copilot">
                AgriCopilot ↗
              </Link>
            )}
            {available.includes("datasets") && (
              <Link onClick={() => setMenu(false)} to="/datasets">
                {t("Help me enter data")} ↗
              </Link>
            )}
          </div>
        )}
        <button
          className="mazra-launch"
          aria-label={t("Ask Mazra")}
          aria-expanded={menu}
          onClick={() => setMenu(!menu)}
        >
          <img src="/images/mazra/idle.webp" alt="" />
        </button>
      </div>
    );
  const vw = window.innerWidth,
    vh = window.innerHeight,
    pad = 12,
    mobile = vw <= 760;
  let x = (vw - size.width) / 2,
    y = (vh - size.height) / 2;
  if (rect) {
    const right = rect.right + 14,
      left = rect.left - size.width - 14;
    x =
      right + size.width <= vw - pad
        ? right
        : left >= pad
          ? left
          : (vw - size.width) / 2;
    y =
      x === left || x === right
        ? rect.top
        : rect.bottom + size.height + 12 <= vh
          ? rect.bottom + 12
          : rect.top - size.height - 12;
    if (mobile && inRail) {
      x = vw - size.width - pad;
      y =
        rect.bottom + size.height + 12 < vh
          ? rect.bottom + 10
          : rect.top - size.height - 10;
    }
  }
  x = Math.max(pad, Math.min(vw - size.width - pad, x));
  y = Math.max(pad, Math.min(vh - size.height - pad, y));
  return (
    <div className="tour-layer">
      {rect ? (
        <motion.div
          className="tour-spot"
          aria-hidden
          animate={{
            left: rect.left - 3,
            top: rect.top - 3,
            width: rect.width + 6,
            height: rect.height + 6,
          }}
          transition={{ duration: reduce ? 0 : 0.18 }}
        />
      ) : (
        <div className="tour-dim" />
      )}
      <motion.div
        role="dialog"
        aria-labelledby="mazra-title"
        ref={bubble}
        initial={false}
        animate={{ x, y }}
        transition={{ duration: reduce ? 0 : 0.23 }}
        className={
          "tour-bubble glass " + (anchor === "finish" ? "celebration" : "")
        }
      >
        <div className="tour-top">
          <img src={"/images/mazra/" + current[3] + ".webp"} alt={t("Mazra")} />
          <div>
            <small>
              {t("Mazra")} · {index + 1} / {seq.length}
            </small>
            <h2 id="mazra-title">{t(current[1])}</h2>
          </div>
          <button onClick={finish} aria-label={t("Skip tour")}>
            <X size={16} />
          </button>
        </div>
        <p>
          {index === 0 && profile.full_name ? profile.full_name + "، " : ""}
          {line}
        </p>
        <div className="tour-actions">
          {index > 0 && (
            <button onClick={() => setIndex(index - 1)}>{t("Previous")}</button>
          )}
          <button
            className="forest-button"
            onClick={() =>
              index === seq.length - 1 ? finish() : setIndex(index + 1)
            }
          >
            {t(
              index === 0
                ? "Start tour"
                : index === seq.length - 1
                  ? "Finish tour"
                  : "Next",
            )}
          </button>
          <button onClick={finish}>{t("Skip tour")}</button>
        </div>
        <div className="tour-audio">
          <button disabled={!service.data?.voice_enabled} onClick={toggleMute}>
            {muted ? <VolumeX size={15} /> : <Volume2 size={15} />}{" "}
            {t(muted ? "Enable narration" : "Mute")}
          </button>
          <button
            aria-label={t("Replay")}
            disabled={muted || !service.data?.voice_enabled}
            onClick={() => replay((v) => v + 1)}
          >
            <RotateCcw size={14} />
          </button>
          {(voiceError || service.data?.voice_enabled === false) && (
            <small>{t("Voice unavailable")}</small>
          )}
        </div>
      </motion.div>
    </div>
  );
}
