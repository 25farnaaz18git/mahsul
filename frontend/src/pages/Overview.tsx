import FarmBriefing from "../components/FarmBriefing";
import "../styles/intelligence.css";
import FarmSection from "../components/FarmSection";
import { useState } from "react";
import { Link,useLocation } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import {
  ArrowUpRight,
  MapPin,
  Droplets,
  Activity,
  Layers,
  Leaf,
  X,
} from "lucide-react";
import { useLang } from "../locales";
import { useFieldContext } from "../components/FieldContext";
import { useResource } from "../services/client";
import {
  metrics,
  type Cycle,
  type Observation,
  type Analysis,
} from "../services/models";
import { NoFarm, QueryState } from "../components/FieldUI";
function Gauge({ value }: { value: number | null }) {
  const { t } = useLang(),
    reduced = useReducedMotion();
  return (
    <div className="gauge">
      <svg viewBox="0 0 200 108" aria-hidden="true">
        {Array.from({ length: 35 }, (_, i) => {
          const a = (Math.PI * i) / 34;
          return (
            <motion.line
              key={i}
              x1={100 - 91 * Math.cos(a)}
              y1={99 - 91 * Math.sin(a)}
              x2={100 - 68 * Math.cos(a)}
              y2={99 - 68 * Math.sin(a)}
              strokeWidth="4.6"
              strokeLinecap="round"
              animate={{
                stroke:
                  value !== null && (i + 1) / 35 <= value / 100
                    ? "hsl(" + String(45 + i * 2.65) + " 42% 44%)"
                    : "#c5d2c2",
              }}
              transition={{ duration: reduced ? 0 : 0.4 }}
            />
          );
        })}
      </svg>
      <strong>{value == null ? "—" : value + "%"}</strong>
      <small>{t(value == null ? "Insufficient data" : "Crop health")}</small>
    </div>
  );
}
export default function Overview() {
  const {pathname}=useLocation();
  const { farm } = useFieldContext(),
    { t, lang } = useLang(),
    [zone, setZone] = useState(""),
    [part, setPart] = useState("");
  const base = farm ? "?farm_id=" + encodeURIComponent(farm.id) : "",
    cycleParam = zone ? "&cycle_id=" + encodeURIComponent(zone) : "",
    cycles = useResource<Cycle[]>(
      farm ? "/farms/" + farm.id + "/cycles" : null,
    ),
    obs = useResource<Observation[]>(base ? "/observations" + base + cycleParam : null),
    analysis = useResource<Analysis>(base ? "/analytics/latest" + base + cycleParam : null),
    alerts = useResource<
      {
        cycle_id?: string;
        severity: string;
        status: string;
        metric: string;
        evidence_json?: { message?: string };
      }[]
    >(base ? "/alerts" + base + cycleParam : null),
    recs = useResource<{ id: string; action_text: string; urgency: string }[]>(
      base ? "/recommendations" + base + cycleParam : null,
    );
  if (!farm) return <NoFarm />;
  const reading = (key: string, cycle?: string) =>
      obs.data?.find(
        (r) =>
          r.parameter === key &&
          r.data_mode === "live" &&
          r.quality_state !== "stale" &&
          (!cycle || r.cycle_id === cycle),
      ),
    aero = farm.system_type === "aeroponics",
    cycle = cycles.data?.find((c) => c.id === zone),
    a = analysis.data,
    sys = t(aero ? "Aeroponics" : "Hydroponics"),
    value = (n: number | null | undefined, unit: string) =>
      n == null
        ? "—"
        : new Intl.NumberFormat(lang, { maximumFractionDigits: 3 }).format(n) +
          " " +
          unit;
  return (
    <>
      <div className="field-title">
        <div>
          <small>
            <i />
            {t("Farm overview")}
          </small>
          <h1>{farm.name}</h1>
        </div>
        <div className="site-location">
          <MapPin size={15} />
          {[farm.city, farm.region, farm.country].filter(Boolean).join(" · ")}
        </div>
      </div>
      {!!cycles.data?.length && (
        <div className="segmented" style={{ display: "flex", flexWrap: "wrap", gap: "6px", marginBottom: "14px" }}>
          <button
            type="button"
            className={!zone ? "forest-button" : "quiet-button"}
            style={{ padding: "6px 14px", fontSize: "0.85rem" }}
            onClick={() => {
              setPart("");
              setZone("");
            }}
          >
            {t("Whole farm")}
          </button>
          {cycles.data.map((c) => (
            <button
              key={c.id}
              type="button"
              className={zone === c.id ? "forest-button" : "quiet-button"}
              style={{ padding: "6px 14px", fontSize: "0.85rem" }}
              onClick={() => {
                setPart("");
                setZone(c.id);
              }}
            >
              {c.crop} {c.planted_at ? `· ${c.planted_at.slice(0, 10)}` : ""}
            </button>
          ))}
        </div>
      )}
      <div className="farm-grid">
        <section className="farm-stage glass">
          <header data-guide="overview">
            <div>
              <small>{t("Conceptual farm view")}</small>
              <h2>{sys}</h2>
            </div>
            <Layers size={22} />
          </header>
          <div className="farm-render">
            <img
              src={
                "/images/twin-" + (aero ? "aeroponic" : "hydroponic") + ".webp"
              }
              alt={sys}
            />
            {(cycles.data || [])
              .filter((c) => c.status === "active")
              .slice(0, 3)
              .map((c, i) => (
                <button
                  className={
                    "crop-pin pin-" +
                    i +
                    (alerts.data?.some(
                      (v) => v.status === "active" && v.cycle_id === c.id,
                    )
                      ? " warning"
                      : "")
                  }
                  key={c.id}
                  aria-pressed={zone === c.id}
                  onMouseEnter={() => {
                    setZone(c.id);
                    setPart("");
                  }}
                  onClick={() => {
                    setZone(c.id);
                    setPart("");
                  }}
                >
                  {c.crop}
                  <i />
                </button>
              ))}
            <button
              className="infra-pin"
              onClick={() => {
                setPart("Reservoir");
                setZone("");
              }}
            >
              {t("Reservoir")} ⊕
            </button>
          </div>
          {(cycle || part) && (
            <div className="zone-card glass">
              <button
                aria-label={t("Close")}
                onClick={() => {
                  setPart("");
                  setZone("");
                }}
              >
                <X size={15} />
              </button>
              <strong>{cycle ? cycle.crop : t(part)}</strong>
              {cycle ? (
                <>
                  <p>
                    {cycle.user_confirmed_stage || t("Stage unreported")} ·{" "}
                    {value(cycle.plant_count, t("plants"))}
                  </p>
                  <p>
                    pH {value(reading("ph", cycle.id)?.value_num, "")} · EC{" "}
                    {value(reading("ec", cycle.id)?.value_num, "mS/cm")}
                  </p>
                  <p>
                    {t("Solution temperature")}{" "}
                    {value(reading("water_temp", cycle.id)?.value_num, "°C")}
                  </p>
                  {alerts.data
                    ?.filter(
                      (v) => v.status === "active" && v.cycle_id === cycle.id,
                    )
                    .map((v, i) => (
                      <p key={i}>
                        {t(v.severity)} · {v.evidence_json?.message || v.metric}
                      </p>
                    ))}
                </>
              ) : (
                <p>{t("Stores the nutrient solution for circulation.")}</p>
              )}
            </div>
          )}
          <footer>
            <span>
              <i />
              {t("Illustrative infrastructure")}
            </span>
            <Link to="/farms">{t("Crop cycles")} ↗</Link>
          </footer>
          {!!cycles.data?.length && (
            <select
              aria-label={t("Crop cycle")}
              value={zone}
              onChange={(e) => {
                setPart("");
                setZone(e.target.value);
              }}
            >
              <option value="">{t("Select a crop cycle")}</option>
              {cycles.data.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.crop} · {c.planted_at?.slice(0, 10) || c.id.slice(0, 6)}
                </option>
              ))}
            </select>
          )}
          <QueryState q={cycles} />
        </section>
        <section className="health-panel glass">
          <div className="card-heading">
            <Activity size={16} />
            <h2>{t("Crop health")}</h2>
          </div>
          <Gauge value={a?.health?.score ?? null} />
          <div className="metric-row">
            <span>{t("Measurement coverage")}</span>
            <b>{value(a?.health?.coverage_pct, "%")}</b>
          </div>
          {(() => {
            const missing = (
              a?.health as { coverage?: { missing?: string[] } } | undefined
            )?.coverage?.missing;
            if (!missing?.length) return null;
            return (
              <div className="missing-hint">
                <small>
                  {t("More measurements are needed")}:{" "}
                  {missing
                    .slice(0, 3)
                    .map((m) =>
                      t(
                        ({
                          ph: "Solution pH",
                          ec: "Electrical conductivity",
                          water_temp: "Solution temperature",
                          reservoir_volume_current: "Reservoir volume",
                          pump_status: "Pump operating status",
                          mist_status: "Misting status",
                          dli: "Daily light exposure",
                        } as Record<string, string>)[m] || m.replaceAll("_", " "),
                      ),
                    )
                    .join(", ")}
                </small>
                <Link to="/datasets">{t("Add missing measurements")} ↗</Link>
              </div>
            );
          })()}
          <div className="metric-row">
            <span>{t("Last analysis")}</span>
            <b>{a?.as_of ? new Date(a.as_of).toLocaleDateString(lang) : "—"}</b>
          </div>
          <Link to="/cropguard">
            {t("Review analysis")} <ArrowUpRight size={14} />
          </Link>
          <QueryState q={analysis} />
        </section>
      </div>
      {pathname==="/hydrotwin" && <FarmSection farm={farm}/>}
      <div className="dash-metrics">
        {metrics.slice(0, 5).map(([k, label]) => {
          const r = reading(k);
          return (
            <article key={k} className="glass reading">
              <small>{t(label)}</small>
              <motion.strong
                key={r?.value_num}
                initial={{ opacity: 0.6 }}
                animate={{ opacity: 1 }}
                dir="ltr"
              >
                {value(r?.value_num, r?.unit || "")}
              </motion.strong>
              <span>
                {r
                  ? t(r.source_type) +
                    " · " +
                    new Date(r.observed_at).toLocaleDateString(lang)
                  : t("Not measured")}
              </span>
            </article>
          );
        })}
      </div>
      <QueryState q={obs} />
      <div className="field-columns">
        <section className="glass field-card">
          <h2>
            <Droplets />
            {t("Resource balance")}
          </h2>
          {[
            [t("Water consumption"), value(a?.resources?.freshwater_in_l, "L")],
            [
              t("Nutrient consumption"),
              value(a?.resources?.nutrient_product_g, "g"),
            ],
            [
              t("Water per kilogram"),
              value(a?.resources?.water_l_per_kg, "L/kg"),
            ],
            [
              t("Predicted harvest"),
              value(a?.yield?.projected_total_fresh_kg, "kg"),
            ],
            [
              t("Estimated biomass"),
              value(a?.yield?.biomass_value, a?.yield?.biomass_unit || ""),
            ],
          ].map(([l, v]) => (
            <div key={l} className="metric-row">
              <span>{l}</span>
              <b dir="ltr">{v}</b>
            </div>
          ))}
        </section>
        <section className="glass field-card">
          <h2>
            <Leaf />
            {t("Active warnings & risks")}
          </h2>
          <QueryState q={alerts} />
          <QueryState q={recs} />
          {alerts.data && (
            <Link className="metric-row" to="/alerts">
              {t("Active alerts")}
              <b>
                {alerts.data.filter((v) => v.status === "active").length} ↗
              </b>
            </Link>
          )}
          {alerts.data?.filter((v) => v.status === "active").length ? (
            alerts.data
              .filter((v) => v.status === "active")
              .slice(0, 3)
              .map((al, idx) => (
                <div key={idx} className="alert-mini-row">
                  <span className={"sev-badge " + al.severity}>{t(al.severity)}</span>
                  <p dir="auto">{al.evidence_json?.message || al.metric}</p>
                </div>
              ))
          ) : (
            alerts.data && (
              <p className="muted-note">
                {t("No active crop or system warnings right now.")}
              </p>
            )
          )}
          <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginTop: "10px" }}>
            <Link className="quiet-button" to="/cropguard">
              {t("Open CropGuard AI")} ↗
            </Link>
            <Link className="quiet-button" to="/datasets">
              {t("Enter a measurement")} ↗
            </Link>
          </div>
        </section>
      </div>
      {(() => {
        try {
          const raw = localStorage.getItem("mahsul:lastCropPhoto:" + farm.id);
          if (!raw) return null;
          const photo = JSON.parse(raw) as {
            at?: string;
            growth_stage_estimate?: string;
            visible_observations?: string[];
            possible_stress_indicators?: string[];
          };
          if (!photo.visible_observations?.length) return null;
          return (
            <section className="glass field-card" style={{ marginTop: "16px" }}>
              <h2>
                <Leaf size={18} /> {t("Latest crop photograph review")}
              </h2>
              {photo.at && (
                <small className="muted-note">
                  {new Date(photo.at).toLocaleString(lang)}
                  {photo.growth_stage_estimate ? ` · ${t(photo.growth_stage_estimate)}` : ""}
                </small>
              )}
              <ul style={{ marginTop: "8px", paddingInlineStart: "18px" }}>
                {photo.visible_observations.slice(0, 4).map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
              {!!photo.possible_stress_indicators?.length && (
                <p className="muted-note" style={{ marginTop: "6px" }}>
                  <strong>{t("Possible stress indicators")}:</strong>{" "}
                  {photo.possible_stress_indicators.join(", ")}
                </p>
              )}
            </section>
          );
        } catch {
          return null;
        }
      })()}
      <FarmBriefing
        farmId={farm.id}
        actions={recs.data}
        cycles={cycles.data}
        observations={obs.data}
        analysis={a}
      />
    </>
  );
}
