import ResearchPlate from "../components/ResearchPlate";
import {JournalAtmosphere, SurveyLens} from "../components/JournalAtmosphere";
import { useLang } from "../locales";
import Language from "../components/Language";
import { useSession, logout } from "../services/session";
import {
  lazy,
  Suspense,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import {
  ArrowDown,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Compass,
  Layers3,
  Menu,
  Mouse,
  ScanLine,
  X,
} from "lucide-react";
import ScrollFloat from "../components/scroll-float/ScrollFloat";
import { InferencePath } from "../components/InferencePath";
import { Brand } from "../components/Brand";
import { Magnetic } from "../components/MotionUI";
import { Terrain, WaterPath } from "../components/StoryArt";
import { chapters, modules } from "../journal/story";
import { baseValues, sensors } from "../journal/instruments";
import type { SensorId } from "../types";
import "../styles/landing.css";
import "../styles/journal-film.css";
const Illustration = lazy(() => import("../components/FarmIllustration"));
gsap.registerPlugin(ScrollTrigger);
const pad = (n: number) => String(n).padStart(2, "0");
const growers = [
  [
    "Smallholder growers",
    "Use manual readings and a simple zone view to investigate changes with the equipment you already have.",
  ],
  [
    "Commercial farms",
    "Compare growing zones, review alerts, and account for daily water and nutrient use.",
  ],
  [
    "Vertical farming teams",
    "Trace mist delivery, air conditions, and reservoir levels through a tower cross-section.",
  ],
  [
    "Agriculture programmes",
    "Review farm-level reports and export authorized observations for planning.",
  ],
];
function ExampleVisual({ step }: { step: number }) {
  const { t } = useLang();
  const [sensor, setSensor] = useState<SensorId>("ec"),
    [zone, setZone] = useState(0);
  const current = sensors.find((s) => s.id === sensor)!;
  if (step >= 1 && step <= 3) {
    const mode = step === 1 ? "water" : step === 2 ? "hydro" : "aero";
    return <figure className={"specimen specimen-"+mode}>
      {mode !== "water" && <img alt="" className="specimen-image" src={"/images/twin-"+(mode==="hydro"?"hydroponic":"aeroponic")+".webp"}/>}
      <div className="specimen-section"><ResearchPlate mode={mode}/></div>
      <figcaption><span>{t("System plate")} / {pad(step+1)}</span><b>{t(chapters[step].tag)}</b></figcaption>
    </figure>
  }
  if (step === 5)
    return (
      <div className="paper-figure">
        <small>{t("FIG. 06 / ILLUSTRATIVE EC TRACE")}</small>
        <h3>{t("Conductivity drift")}</h3>
        <svg
          viewBox="0 0 400 132"
          role="img"
          aria-label={t(
            "Increasing example EC values with an illustrative dashed outlook",
          )}
        >
          <defs>
            <pattern
              id="trace-grid"
              width="40"
              height="26"
              patternUnits="userSpaceOnUse"
            >
              <path d="M40 0H0V26" fill="none" stroke="#c9d4bd" />
            </pattern>
          </defs>
          <rect width="400" height="132" fill="url(#trace-grid)" />
          <path
            className="plot-draw"
            d="M0 112 25 104 53 111 79 89 111 93 132 78 161 87 189 58 215 66 239 48 266 55 291 36"
            fill="none"
            stroke="#316b49"
            strokeWidth="4"
          />
          <path
            d="m291 36 25-4 27-12 27 4 30-18"
            fill="none"
            stroke="#a46e35"
            strokeDasharray="5 5"
            strokeWidth="3"
          />
        </svg>
        <div className="figure-legend">
          <span>{t("Observation")}</span>
          <span>{t("Illustrative outlook")}</span>
        </div>
        <InferencePath />
      </div>
    );
  if (step === 6)
    return (
      <div className="paper-figure">
        <small>{t("FIG. 07 / DAILY WATER BALANCE")}</small>
        <h3>{t("Make-up water")}</h3>
        {[
          ["Current", 50],
          ["Proposed", 45],
        ].map(([l, v]) => (
          <div className="compare-bar" key={l}>
            <span>{t(String(l))}</span>
            <i style={{ width: Number(v) * 1.35 + "%" }} />
            <b>{v} L</b>
          </div>
        ))}
        <p>
          {t(
            "Example assumption: recover 5 L/day of previously lost return water.",
          )}
        </p>
        <Link to="/optimizer">
          {t("Explore the calculation")} <ArrowUpRight size={16} />
        </Link>
      </div>
    );
  return (
    <div className={"technical-figure " + (step === 7 ? "twin-reveal" : "")}>
      <div className="figure-head">
        <span>
          <i />{" "}
          {step === 7
            ? t("HYDROTWIN / SYSTEM STUDY")
            : t("System plate") + " / " + pad(step + 1)}
        </span>
        <ScanLine size={17} />
      </div>
      <Suspense fallback={<div className="skeleton" />}>
        <Illustration
          view={step === 2 || step === 3 ? "section" : "overview"}
          system={step === 3 ? "aero" : "hydro"}
          zone={zone}
          zones={3}
          values={baseValues}
          onZone={setZone}
          activeSensor={sensor}
          onSensor={(id) => setSensor(id as SensorId)}
          compact
        />
      </Suspense>
      <div className="figure-foot">
        <span>{t(String(current.name))}</span>
        <strong>
          {baseValues[sensor]} {current.unit}
        </strong>
      </div>
    </div>
  );
}
export default function Landing() {
  const { t, lang } = useLang(),
    { user } = useSession();
  const [annotation, setAnnotation] = useState(false);
  const root = useRef<HTMLDivElement>(null),
    stage = useRef<HTMLElement>(null),
    trigger = useRef<ScrollTrigger | null>(null),
    smooth = useRef<Lenis | null>(null);
  const [step, setStep] = useState(0),
    [menu, setMenu] = useState(false),
    [grower, setGrower] = useState(0),
    [module, setModule] = useState(0);
  const motionPreference = useReducedMotion(),
    [shortScreen, setShortScreen] = useState(() => window.innerHeight < 590);
  useEffect(() => {
    const media = matchMedia("(max-height:589px)");
    const update = () => setShortScreen(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  const reduced = motionPreference || shortScreen,
    chapter = chapters[step],
    mod = modules[module];
  useLayoutEffect(() => {
    if (!root.current || !stage.current || reduced) return;
    const lenis = new Lenis({
      duration: 0.88,
      anchors: false,
      autoRaf: false,
      syncTouch: false,
    });
    smooth.current = lenis;
    const tick = (time: number) => lenis.raf(time * 1000);
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(tick);
    const ctx = gsap.context(() => {
      const timeline = gsap.timeline({
        defaults: { ease: "none" },
        scrollTrigger: {
          trigger: stage.current,
          start: "top top",
          end: () =>
            "+=" +
            Math.max(380, Math.min(760, window.innerHeight * 0.73)) * 7.4,
          pin: true,
          scrub: 0.35,
          anticipatePin: 1,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            const pos = self.progress * 7.4;
            const current = Math.min(7, Math.floor(pos + 0.31));
            setStep(current);
            const local = Math.min(1, Math.max(0, pos - current + 0.31));
            stage.current?.style.setProperty("--chapter-phase", String(local));
            stage.current?.style.setProperty(
              "--story-progress",
              String(self.progress),
            );
          },
        },
      });
      trigger.current = timeline.scrollTrigger ?? null;
      timeline
        .to(".desert-photo", { scale: 1.16, xPercent: -3, duration: 2 }, 0)
        .fromTo(
          ".interior-layer",
          {
            clipPath:
              "polygon(0 102%, 35% 110%, 70% 108%, 100% 103%, 100% 112%, 0 112%)",
          },
          {
            clipPath:
              "polygon(0 0%, 35% -8%, 70% -10%, 100% -3%, 100% 102%, 0 102%)",
            duration: 1.03,
          },
          0.35,
        )
        .fromTo(
          ".interior-photo",
          { scale: 1.15 },
          { scale: 1.01, duration: 2.9 },
          0.45,
        )
        .fromTo(
          ".water-thread",
          { strokeDashoffset: 1 },
          { strokeDashoffset: 0, duration: 0.85 },
          0.19,
        )
        .to(".water-trace", { autoAlpha: 0, duration: 0.5 }, 1.65)
        .to(".field-veil", { opacity: 0.87, duration: 0.85 }, 1.55)
        .to(
          ".interior-photo",
          { yPercent: -3, scale: 1.11, duration: 4.2 },
          3.2,
        );
      gsap.fromTo(
        ".platform-photo",
        { scale: 1.12 },
        {
          scale: 1,
          yPercent: 4,
          scrollTrigger: {
            trigger: "#platform",
            start: "top bottom",
            end: "bottom top",
            scrub: true,
          },
        },
      );
    }, root);
    const refresh = () => ScrollTrigger.refresh();
    document.fonts.ready.then(() => {
      if (smooth.current === lenis) refresh();
    });
    return () => {
      ctx.revert();
      trigger.current = null;
      gsap.ticker.remove(tick);
      lenis.destroy();
      smooth.current = null;
    };
  }, [reduced]);
  function go(n: number) {
    const dest = Math.max(0, Math.min(7, n)),
      tr = trigger.current;
    if (!tr || reduced) {
      setStep(dest);
      document
        .getElementById("journal")
        ?.scrollIntoView({ behavior: "instant" });
      return;
    }
    const y = tr.start + (tr.end - tr.start) * (dest / 7.4);
    smooth.current?.scrollTo(y, { duration: 0.68, force: true });
  }
  function section(id: string) {
    setMenu(false);
    if (id === "journal") return go(0);
    const target = document.getElementById(id);
    if (target) {
      if (smooth.current) smooth.current.scrollTo(target, { offset: -50 });
      else target.scrollIntoView();
    }
  }
  return (
    <div className="landing" ref={root}>
      <a className="skip" href="#platform">
        {t("Skip field journal")}
      </a>
      <section
        id="journal"
        className={
          "journal scene-" + step + (reduced ? " reduced-journal" : "")
        }
        ref={stage}
        aria-label={t("Interactive field journal")}
      >
        <header className="public-header">
          <Brand />
          <nav aria-label={t("Main navigation")}>
            <button className="selected-nav" onClick={() => section("journal")}>
              {t("Field journal")}
            </button>
            <button onClick={() => section("platform")}>{t("Platform")}</button>
            <button onClick={() => section("mission")}>{t("Mission")}</button>
          </nav>
          <div className="head-right">
            <Language />
            <Link
              className="header-account"
              to={user ? "/settings" : "/register"}
            >
              {t(user ? "Profile" : "Create account")}
            </Link>
            <Magnetic>
              <Link className="launch" to={user ? "/dashboard" : "/login"}>
                {t(user ? "My dashboard" : "Log in")} <ArrowUpRight size={16} />
              </Link>
            </Magnetic>
            {user && (
              <button className="header-account" onClick={() => void logout()}>
                {t("Log out")}
              </button>
            )}
            <button
              className="mobile-menu"
              onClick={() => setMenu(!menu)}
              aria-label={t("Navigation")}
              aria-expanded={menu}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
          {menu && (
            <div className="mobile-pop"><Link to={user?"/settings":"/register"}>{t(user?"Profile":"Create account")}</Link>{user&&<button onClick={()=>void logout()}>{t("Log out")}</button>}
              {["journal", "platform", "mission"].map((x) => (
                <button key={x} onClick={() => section(x)}>
                  {t(
                    x === "journal"
                      ? "Field journal"
                      : x === "platform"
                        ? "Platform"
                        : "Mission",
                  )}
                </button>
              ))}
            </div>
          )}
        </header>
        <div className="scene-window">
          <picture className="scene-photo desert-photo">
            <source
              media="(max-width: 650px)"
              srcSet="/images/desert-greenhouse-mobile.webp"
            />
            <img
              src="/images/desert-greenhouse.webp"
              alt={t(
                "An illuminated hydroponic research greenhouse among Arabian desert dunes at dusk",
              )}
              fetchPriority="high"
            />
          </picture>
          <div className="interior-layer">
            <picture className="scene-photo interior-photo">
              <source
                media="(max-width: 650px)"
                srcSet="/images/hydroponic-interior-mobile.webp"
              />
              <img
                src="/images/hydroponic-interior.webp"
                alt={t("Rows of soil-free plants in a controlled growing room")}
              />
            </picture>
          </div>
          <div className="scene-shade" /><JournalAtmosphere/><SurveyLens step={step}/><div className="chapter-strip" aria-hidden="true">{chapters.map((c,i)=><i key={c.label} className={i===step?"current":i<step?"past":""}/>)}</div>
          <div className="air-light" aria-hidden="true" />
          <div className="field-veil" />
          <WaterPath />
          <div className="scene-overline">
            <span>
              <i /> maḥṣūl {t("Field journal")}
            </span>
            <span className="journal-divider" /> <span>{t("VOL. 01")}</span>
          </div>
          <div className="scene-center">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={step + lang}
                className="scene-copy"
                initial={reduced ? false : { y: 14, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                exit={reduced ? {} : { y: -9, opacity: 0 }}
                transition={{ duration: 0.22 }}
              >
                <div className="chapter-kicker">
                  <span>{pad(step + 1)} / 08</span>
                  <b /> {t(String(chapter.kicker))}
                </div>
                <h1 aria-label={chapter.lines.map(t).join(" ")}>
                  {chapter.lines.map((line, i) => (
                    <span className="line-mask" key={line}>
                      <motion.span
                        initial={reduced ? false : { y: "104%" }}
                        animate={{ y: 0 }}
                        transition={{
                          duration: 0.65,
                          delay: i * 0.055,
                          ease: [0.22, 0.8, 0.25, 1],
                        }}
                        className={
                          i === chapter.lines.length - 1 ? "italic-line" : ""
                        }
                      >
                        {t(String(line))}
                      </motion.span>
                    </span>
                  ))}
                </h1>
                <p>{t(String(chapter.body))}</p>
                <div className="story-actions">
                  {step < 7 ? (
                    <Magnetic>
                      <button
                        className="primary-pill"
                        onClick={() => go(step + 1)}
                      >
                        {t(step === 0 ? "Explore the story" : "Next chapter")}{" "}
                        <ArrowDown size={17} />
                      </button>
                    </Magnetic>
                  ) : (
                    <Link
                      className="primary-pill"
                      to={user ? "/dashboard" : "/register"}
                    >
                      {t(user ? "My dashboard" : "Get started")}{" "}
                      <ArrowUpRight size={17} />
                    </Link>
                  )}
                  <Link
                    className="story-link"
                    to={user ? "/hydrotwin" : "/register"}
                  >
                    <Layers3 size={16} />{" "}
                    {t(user ? "HydroTwin" : "Create account")}{" "}
                    <ArrowUpRight size={13} />
                  </Link>
                </div>
              </motion.div>
            </AnimatePresence>
            {step >= 1 && (
              <div className="story-exhibit" key={step}>
                <ExampleVisual step={step} />
              </div>
            )}
          </div>
          {step === 0 && (
            <div className="station-marker">
              <span /> <i />
              <button
                aria-expanded={annotation}
                onClick={() => setAnnotation(!annotation)}
              >
                {t("RESEARCH STATION 01")} ⊕
              </button>
              {annotation && (
                <aside>
                  {t(
                    "Inside the greenhouse, recirculating channels return water to the reservoir.",
                  )}
                </aside>
              )}
            </div>
          )}
          <div className="scene-bottom">
            <span className="scroll-cue">
              <Mouse size={15} /> {t("SCROLL TO EXPLORE")}{" "}
              <span className="cue-line" />
            </span>
            <div className="location-plate">
              <Terrain />
              <div>
                <small>
                  {t(step < 2 ? "FIELD LOCATION" : "FIELD SUBJECT")}
                </small>
                <strong>{t(String(chapter.tag))}</strong>
              </div>
              <Compass size={17} />
            </div>
          </div>
        </div>
      </section>
      <section className="platform-section" id="platform">
        <div className="editor-kicker">
          <i /> {t("THE PLATFORM")}
        </div>
        <div className="platform-heading">
          <h2>
            {t("Inside the")} <em>{t("digital farm.")}</em>
          </h2>
          <p>
            {t("Seven instruments for understanding your growing environment.")}
          </p>
        </div>
        <div className="module-spread">
          <div className="module-list">
            {modules.map((m, i) => (
              <button
                key={m.path}
                aria-pressed={module===i} onFocus={() => setModule(i)} onClick={() => setModule(i)}
                className={module === i ? "active" : ""}
              >
                <small>{pad(i + 1)}</small>
                <span>{t(String(m.name))}</span>
                <ArrowDownRight size={18} />
              </button>
            ))}
          </div>
          <div className={"module-poster engine-"+module} key={mod.path}><span className="plate-number" aria-hidden="true">{pad(module+1)}</span>
            <img
              className="platform-photo"
              src={["/images/desert-greenhouse.webp","/images/hydroponic-interior.webp","/images/twin-hydroponic.webp","/images/hydroponic-interior.webp","/images/twin-aeroponic.webp","/images/twin-hydroponic.webp","/images/desert-greenhouse.webp"][module]}
              alt=""
              loading="lazy"
            />
            <div className="poster-caption">
              <small>{t(String(mod.category))}</small>
              <h3>{t(String(mod.name))}</h3>
              <p>{t(String(mod.desc))}</p>
              <Link to={mod.path}>
                {t("Open module")} <ArrowUpRight size={17} />
              </Link>
            </div>
          </div>
        </div>
      </section>
      <section id="mission" className="mission-section">
        <div>
          <div className="editor-kicker">
            <i /> {t("OUR MISSION")}
          </div>
          <h2>
            {t("Built for")} <em>{t("every grower.")}</em>
          </h2>
          <p>
            {t(
              "Make the conditions around each root easier to see, measure, and understand in water-scarce regions.",
            )}
          </p>
        </div>
        <div className="growers">
          {growers.map(([g, d], i) => (
            <div key={g}>
              <button
                onClick={() => setGrower(grower === i ? -1 : i)}
                aria-expanded={i === grower}
              >
                {t(String(g))}
                <span>{i === grower ? "−" : "+"}</span>
              </button>
              {i === grower && <p>{t(String(d))}</p>}
            </div>
          ))}
        </div>
      </section>
      <footer className="journal-footer"><svg className="footer-contours" viewBox="0 0 900 450" preserveAspectRatio="none" aria-hidden="true">{Array.from({length:15},(_,i)=><path key={i} d={`M-60 ${110+i*13} Q120 ${-14+i*16} 340 ${150+i*9} T980 ${100+i*13}`}/>)}</svg>
        <div className="footer-cta">
          <div>
            <small>{t("GROW BEYOND LIMITS.")}</small>
            <h2>
              {t("The future of farming is")}{" "}
              <em>{t("growing without limits.")}</em>
            </h2>
          </div>
          <div>
            <Link
              className="primary-pill"
              to={user ? "/dashboard" : "/register"}
            >
              {t(user ? "My dashboard" : "Get started")}{" "}
              <ArrowUpRight size={17} />
            </Link>
            <Link className="story-link" to={user ? "/hydrotwin" : "/register"}>
              {t(user ? "HydroTwin" : "Create account")}{" "}
              <ArrowRight size={16} />
            </Link>
          </div>
        </div>
        <ScrollFloat
          containerClassName="footer-brand"
          distance={50}
          stretch={1.12}
          stagger={0.035}
          scrollStart="top bottom"
          scrollEnd="bottom bottom"
          ease="power2.out"
        >
          maḥṣūl
        </ScrollFloat>
        <div className="footer-end">
          <span>DATANYX 2026 · AGROTECH / 1801</span>
          <button onClick={() => section("journal")}>
            {t("Back to field journal ↑")}
          </button>
        </div>
      </footer>
    </div>
  );
}
