import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Droplets,
  HeartPulse,
  Leaf,
  ShieldAlert,
  Sprout,
  TrendingUp,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useLang } from "../locales";
import { request, useResource, query } from "../services/client";
import { useCycleHistory } from "../services/cycleHistory";
import type { Farm, Cycle, Observation } from "../services/models";
import { Notice, QueryState, useAction } from "./FieldUI";
import Plot from "./SensorPlot";
import { AquaPanel, LabPanel } from "./WaterIntelligence";
import "../styles/intelligence.css";

type Target = {
  parameter: string;
  crop: string;
  stage: string | null;
  unit: string | null;
  min_value: number | null;
  max_value: number | null;
  source_url?: string;
};

type Health = {
  health?: {
    score: number | null;
    status?: string;
    coverage_pct: number;
    coverage?: { missing?: string[]; stale?: string[] };
  };
  as_of?: string;
  recommendations?: { action_text: string; rationale?: string; urgency?: string }[];
  alerts?: { metric: string; message: string; severity: string }[];
};

type Forecast = {
  status: string;
  biomass_value?: number;
  biomass_unit?: string;
  projected_total_fresh_kg?: number | null;
  limitations?: string[];
  model_id?: string;
  model_version?: string;
};

type Intervention = {
  id: string;
  action_code: string;
  applied_at: string;
  status: string;
  details?: { notes?: string; action_text?: string };
};

const labels: Record<string, string> = {
  ph: "Solution pH",
  ec: "Electrical conductivity",
  tds: "Dissolved solids",
  humidity: "Humidity",
  air_temp: "Air temperature",
  water_temp: "Solution temperature",
  dli: "Daily light exposure",
  pump_status: "Pump operating status",
  mist_status: "Misting status",
  plant_height: "Plant height",
  biomass: "Plant biomass",
  reservoir_volume_current: "Reservoir",
  nutrients_added: "Nutrients added",
  water_added: "Water added",
  water_discharged: "Water discharged",
  circulation: "Circulation",
  light: "Daily light exposure",
};

const questions: Record<string, string> = {
  growthsense: "Explain my crop growth.",
  cropguard: "Which crop warning should I check first?",
  yield: "What data does my yield forecast need?",
  optimizer: "How is my farm using water?",
  farmlab: "Explain this simulation result.",
};

type Props = { farm: Farm; cycle: Cycle; rows: Observation[]; targets: Target[] };

const day = (date: string) => date.slice(0, 10);

function DateText({ date }: { date?: string | null }) {
  const { lang, t } = useLang();
  return <>{date ? new Date(date).toLocaleDateString(lang) : t("Not measured")}</>;
}

function Reading({
  label,
  value,
}: {
  label: string;
  value: React.ReactNode;
}) {
  const { t } = useLang();
  return (
    <div className="intel-reading">
      <small>{t(label)}</small>
      <strong>{value ?? "—"}</strong>
    </div>
  );
}

function series(rows: Observation[], key: string) {
  return rows.filter((r) => r.parameter === key && r.value_num !== null);
}

function trendRows(rows: Observation[], key: string, lang: string) {
  return series(rows, key).map((r) => ({
    x: new Date(r.observed_at).toLocaleDateString(lang, {
      month: "short",
      day: "numeric",
      year: "2-digit",
    }),
    value: r.value_num!,
  }));
}

function Chart({ rows, k }: { rows: Observation[]; k: string }) {
  const { t, lang } = useLang();
  const data = trendRows(rows, k, lang);
  const unit = series(rows, k)[0]?.unit;
  return (
    <section className="glass field-card">
      <h2>{t(labels[k] || k)}</h2>
      {data.length ? (
        <Plot
          data={data}
          series={[{ label: t(labels[k] || k), key: "value" }]}
          unit={unit}
          height={185}
        />
      ) : (
        <p className="muted-note">{t("Not measured in this period.")}</p>
      )}
    </section>
  );
}

function matchTarget(ts: Target[], key: string, stage: string | null) {
  const normalized = (s: string) =>
    ({
      air_temp_c: "air_temp",
      water_temp_c: "water_temp",
      ec_ms_cm: "ec",
      humidity_pct: "humidity",
      dli_mol_m2_day: "dli",
    })[s] || s;
  const possible = ts.filter((v) => normalized(v.parameter) === key);
  return (
    possible.find((v) => stage && v.stage === stage) ||
    possible.find((v) => !v.stage || v.stage === "general")
  );
}

function state(value: number | null, target?: Target) {
  if (value === null || !target || (target.min_value === null && target.max_value === null))
    return "No reference range";
  if (target.min_value !== null && value < target.min_value) return "Below range";
  if (target.max_value !== null && value > target.max_value) return "Above range";
  return "Within range";
}

function RangeTable({
  rows,
  targets,
  cycle,
}: {
  rows: Observation[];
  targets: Target[];
  cycle: Cycle;
}) {
  const { t } = useLang();
  return (
    <section className="glass field-card">
      <h2>{t("Growing conditions vs stage targets")}</h2>
      <div className="range-matrix">
        {["ph", "ec", "air_temp", "water_temp", "humidity", "dli", "nutrients_added"].map(
          (k) => {
            const r = series(rows, k).at(-1);
            const ref = matchTarget(targets, k, cycle.user_confirmed_stage);
            const comparable =
              ref &&
              (!ref.unit || !r?.unit || ref.unit.toLowerCase() === r.unit.toLowerCase());
            const status = r
              ? state(r.value_num, comparable ? ref : undefined)
              : "Not measured";
            const statusClass =
              status === "Within range"
                ? "is-ok"
                : status === "Above range" || status === "Below range"
                  ? "is-warn"
                  : "is-muted";
            return (
              <div key={k} className={"range-cell " + statusClass}>
                <small>{t(labels[k])}</small>
                <b dir="ltr">{r ? `${r.value_num} ${r.unit || ""}` : "—"}</b>
                <span className={"status-pill " + statusClass}>{t(status)}</span>
                {comparable && (
                  <small dir="ltr">
                    {t("Target")}: {ref.min_value ?? "—"} – {ref.max_value ?? "—"}{" "}
                    {ref.unit}
                  </small>
                )}
              </div>
            );
          },
        )}
      </div>
    </section>
  );
}

/* ───────────────────────── GROWTHSENSE AI ───────────────────────── */

function Growth(p: Props) {
  const { t } = useLang();
  const c = p.cycle as Cycle & { transplant_at?: string; expected_harvest_at?: string };
  const startDate = c.transplant_at || c.planted_at;
  const daysElapsed = startDate
    ? Math.max(0, Math.floor((Date.now() - Date.parse(startDate)) / 86400000))
    : null;
  const illustrativeDays =
    c.crop.toLowerCase() === "tomato"
      ? 90
      : c.crop.toLowerCase() === "basil"
        ? 45
        : 35;
  const daysToHarvest =
    c.expected_harvest_at != null
      ? Math.max(0, Math.ceil((Date.parse(c.expected_harvest_at) - Date.now()) / 86400000))
      : null;

  const stages = [
    { key: "seedling", label: "Seedling" },
    { key: "vegetative", label: "Vegetative" },
    { key: "flowering", label: c.crop.toLowerCase() === "tomato" ? "Flowering & fruit" : "Maturing" },
    { key: "harvest", label: "Harvest ready" },
  ];
  const currentStage = (c.user_confirmed_stage || "").toLowerCase();
  const activeIdx = Math.max(
    0,
    stages.findIndex((s) => currentStage.includes(s.key)),
  );

  const checklist = [
    `Verify solution pH stays within crop target (${matchTarget(p.targets, "ph", c.user_confirmed_stage)?.min_value ?? 5.8}–${matchTarget(p.targets, "ph", c.user_confirmed_stage)?.max_value ?? 6.5}).`,
    `Confirm electrical conductivity (EC) matches ${c.user_confirmed_stage || "active"} stage nutrient demand.`,
    `Inspect root-zone solution temperature (ideal 18–22 °C) and reservoir circulation.`,
    `Log plant height and daily light exposure (DLI) to track growth rate.`,
  ];

  return (
    <>
      <div className="growth-cover">
        <div className="growth-cover-meta">
          <span className="stage-badge">
            <Sprout size={14} /> {c.user_confirmed_stage || t("Stage unreported")}
          </span>
          {c.cultivar && <span className="stage-badge">{c.cultivar}</span>}
        </div>
        <h2>{c.crop}</h2>
        <p style={{ maxWidth: "60ch", opacity: 0.92 }}>
          {t("Typical reference cycle")}: ~{illustrativeDays} {t("days")} (
          {t("illustrative benchmark, not a guaranteed harvest date")}).
        </p>
      </div>

      {/* Interactive Crop Lifecycle Timeline */}
      <div className="life-line">
        {stages.map((st, idx) => (
          <div
            key={st.key}
            className={
              "lifecycle-step " +
              (idx < activeIdx ? "is-past" : idx === activeIdx ? "is-current" : "")
            }
          >
            <small>
              {t("Stage")} {idx + 1}
            </small>
            <b>{t(st.label)}</b>
          </div>
        ))}
      </div>

      <div className="dash-metrics">
        <Reading
          label="Planting date"
          value={c.planted_at ? <DateText date={c.planted_at} /> : null}
        />
        <Reading label="Days since planting" value={daysElapsed} />
        <Reading
          label="Expected harvest"
          value={
            c.expected_harvest_at ? <DateText date={c.expected_harvest_at} /> : null
          }
        />
        <Reading
          label="Estimated days remaining"
          value={daysToHarvest != null ? `${daysToHarvest} d` : "—"}
        />
      </div>

      <div className="field-columns">
        <Chart rows={p.rows} k="plant_height" />
        <Chart rows={p.rows} k="biomass" />
      </div>

      <RangeTable {...p} />

      <section className="glass field-card">
        <h2>
          <ClipboardCheck size={18} /> {t("Daily crop care checklist")}
        </h2>
        <ul className="care-checklist">
          {checklist.map((item, i) => (
            <li key={i}>
              <CheckCircle2 size={15} /> <span>{t(item)}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

/* ───────────────────────── CROPGUARD AI ───────────────────────── */

function Guard(p: Props) {
  const { t, lang } = useLang();
  const cache = useQueryClient();
  const key = query({ farm_id: p.farm.id, cycle_id: p.cycle.id });
  const q = useResource<Health>("/analytics/latest?" + key);
  const interventions = useResource<Intervention[]>(
    "/interventions?" + key,
  );
  const action = useAction();
  const [k, set] = useState("ph");
  const [note, setNote] = useState("");

  const ref = matchTarget(p.targets, k, p.cycle.user_confirmed_stage);
  const readings = series(p.rows, k);
  const events = readings
    .map((r, i) => ({
      r,
      level: state(
        r.value_num,
        ref && (!ref.unit || !r.unit || ref.unit.toLowerCase() === r.unit.toLowerCase())
          ? ref
          : undefined,
      ),
      prior: i ? state(readings[i - 1].value_num, ref) : "",
    }))
    .filter(
      (v) =>
        v.level === "Above range" ||
        v.level === "Below range" ||
        (v.level === "Within range" &&
          ["Above range", "Below range"].includes(v.prior)),
    );

  const h = q.data?.health;
  const missingList = h?.coverage?.missing || [];
  const staleList = h?.coverage?.stale || [];

  const coreHealthParams = [
    "ph",
    "ec",
    "water_temp",
    "reservoir_volume_current",
    p.farm.system_type === "aeroponics" ? "mist_status" : "pump_status",
    "dli",
  ];

  async function logIntervention() {
    if (!note.trim()) return;
    await action.run(async () => {
      await request("/interventions", {
        method: "POST",
        data: {
          farm_id: p.farm.id,
          cycle_id: p.cycle.id,
          action_code: "manual_corrective_action",
          status: "applied",
          details: { notes: note.trim() },
        },
      });
      setNote("");
      await interventions.refetch();
      await cache.invalidateQueries({ queryKey: ["api"] });
    });
  }

  return (
    <>
      <section className="glass field-card diagnostic">
        <div
          className="health-dial"
          style={{ "--score": (h?.score ?? 0) + "%" } as React.CSSProperties}
        >
          <b>{h?.score == null ? "—" : h.score + "%"}</b>
        </div>
        <div style={{ flex: 1 }}>
          <small>
            <HeartPulse size={14} /> {t("Crop health index")}
          </small>
          <h2>{t("CropGuard diagnostic")}</h2>
          <p>
            {t("Measurement coverage")}:{" "}
            <strong>{h?.coverage_pct == null ? "—" : h.coverage_pct + "%"}</strong>{" "}
            ({t("Health and measurement completeness are tracked separately")})
          </p>
          {q.data?.as_of && (
            <small>
              {t("Last analysis")}: <DateText date={q.data.as_of} />
            </small>
          )}
          <QueryState q={q} />
          <div style={{ marginTop: "10px", display: "flex", gap: "8px", flexWrap: "wrap" }}>
            <button
              className="forest-button"
              disabled={action.busy}
              onClick={() =>
                void action.run(async () => {
                  await request("/analytics/run", {
                    method: "POST",
                    data: { farm_id: p.farm.id, cycle_id: p.cycle.id },
                  });
                  await q.refetch();
                })
              }
            >
              {t("Run crop assessment")}
            </button>
            <Link className="quiet-button" to="/datasets#crop-photo" state={{ cycle: p.cycle.id }}>
              {t("Analyze crop photograph")} ↗
            </Link>
          </div>
          {action.message && <p>{t(action.message)}</p>}
        </div>
      </section>

      {/* Farmer-friendly missing & stale explanation */}
      {(missingList.length > 0 || staleList.length > 0) && (
        <section className="glass field-card">
          <h2>{t("Data completeness & measurements needed")}</h2>
          {missingList.length > 0 && (
            <p>
              {t("Your crop assessment is incomplete because")}{" "}
              <strong>
                {missingList.map((m) => t(labels[m] || m.replaceAll("_", " "))).join(", ")}
              </strong>{" "}
              {t("have not been recorded yet. Missing data is not treated as an unhealthy plant.")}
            </p>
          )}
          {staleList.length > 0 && (
            <p>
              {t("Measurements need updating for")}:{" "}
              <strong>
                {staleList.map((m) => t(labels[m] || m.replaceAll("_", " "))).join(", ")}
              </strong>
              .
            </p>
          )}
          <Link className="quiet-button" to="/datasets" state={{ cycle: p.cycle.id }}>
            {t("Add missing measurements")} ↗
          </Link>
        </section>
      )}

      {/* Individual parameter health cards */}
      <section className="glass field-card">
        <h2>{t("Individual parameter health")}</h2>
        <div className="range-matrix">
          {coreHealthParams.map((param) => {
            const latestRow = p.rows.filter((r) => r.parameter === param).at(-1);
            const isMissing = missingList.includes(param);
            const paramRef = matchTarget(p.targets, param, p.cycle.user_confirmed_stage);
            const st = latestRow
              ? latestRow.value_num != null
                ? state(latestRow.value_num, paramRef)
                : latestRow.value_text || "Recorded"
              : isMissing
                ? "Not measured"
                : "Not measured";
            return (
              <div key={param} className="range-cell">
                <small>{t(labels[param] || param)}</small>
                <b dir="ltr">
                  {latestRow
                    ? latestRow.value_num != null
                      ? `${latestRow.value_num} ${latestRow.unit || ""}`
                      : latestRow.value_text
                    : "—"}
                </b>
                <span>{t(st)}</span>
              </div>
            );
          })}
        </div>
      </section>

      {/* Active alerts + what/why/action */}
      <section className="glass field-card">
        <h2>
          <ShieldAlert size={18} /> {t("Active warnings & corrective actions")}
        </h2>
        {q.data?.alerts?.length ? (
          <div className="alerts-detail-list">
            {q.data.alerts.map((v, i) => (
              <article key={i} className="alert-detail-card">
                <div className="metric-row">
                  <strong>{t(labels[v.metric] || v.metric.replaceAll("_", " "))}</strong>
                  <span className={"sev-badge " + v.severity}>{t(v.severity)}</span>
                </div>
                <p>
                  <strong>{t("What happened")}:</strong> {v.message}
                </p>
                {q.data?.recommendations?.[i] && (
                  <p>
                    <strong>{t("Recommended action")}:</strong>{" "}
                    {q.data.recommendations[i].action_text}
                  </p>
                )}
              </article>
            ))}
          </div>
        ) : (
          <p className="muted-note">
            {t(
              q.data?.health
                ? "No active warnings detected for the recorded measurements."
                : "Run crop assessment after logging measurements.",
            )}
          </p>
        )}
      </section>

      {/* Historical anomaly timeline */}
      <section className="glass field-card">
        <div className="brief-header">
          <div>
            <h2>{t("Historical anomaly timeline")}</h2>
            <p className="muted-note">
              {t("Past readings are compared with the selected crop reference range.")}
            </p>
          </div>
          <select value={k} onChange={(e) => set(e.target.value)}>
            {["ph", "ec", "water_temp", "air_temp", "humidity"].map((s) => (
              <option key={s} value={s}>
                {t(labels[s])}
              </option>
            ))}
          </select>
        </div>
        <Plot
          data={trendRows(p.rows, k, lang).map((v) => ({
            ...v,
            lower: ref?.min_value ?? undefined,
            upper: ref?.max_value ?? undefined,
          }))}
          series={[
            { key: "value", label: t(labels[k]) },
            { key: "lower", label: t("Lower limit"), dash: true },
            { key: "upper", label: t("Upper limit"), dash: true },
          ]}
          unit={readings[0]?.unit}
          height={210}
        />
        <div className="event-stream">
          {events.length ? (
            events
              .slice()
              .reverse()
              .map(({ r, level, prior }) => (
                <div key={r.id}>
                  <DateText date={r.observed_at} />
                  <b dir="ltr">
                    {r.value_num} {r.unit}
                  </b>
                  <span>
                    {level === "Within range" && prior
                      ? t("Recovered within range")
                      : t(level)}
                  </span>
                </div>
              ))
          ) : (
            <p className="muted-note" style={{ paddingTop: "8px" }}>
              {t("No out-of-range readings detected in this window.")}
            </p>
          )}
        </div>
      </section>

      {/* Intervention history */}
      <section className="glass field-card">
        <h2>{t("Intervention history")}</h2>
        <div style={{ display: "flex", gap: "8px", marginBottom: "12px", flexWrap: "wrap" }}>
          <input
            type="text"
            placeholder={t("Log corrective action (e.g. Adjusted pH to 6.0)")}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            style={{ flex: 1, minWidth: "220px" }}
          />
          <button
            type="button"
            className="forest-button"
            disabled={action.busy || !note.trim()}
            onClick={() => void logIntervention()}
          >
            {t("Log action")}
          </button>
        </div>
        {interventions.data?.length ? (
          interventions.data.slice(0, 6).map((iv) => (
            <div key={iv.id} className="metric-row">
              <span>{iv.details?.notes || iv.details?.action_text || iv.action_code}</span>
              <small>
                <DateText date={iv.applied_at} />
              </small>
            </div>
          ))
        ) : (
          <p className="muted-note">{t("No corrective interventions logged yet.")}</p>
        )}
      </section>
    </>
  );
}

/* ───────────────────────── YIELDSENSE AI ───────────────────────── */

function Yield(p: Props) {
  const { t } = useLang();
  const [forecast, set] = useState<Forecast>();
  const a = useAction();
  const supported =
    p.cycle.crop.toLowerCase() === "lettuce" &&
    p.farm.system_type === "hydroponics";
  const harvest = (p.cycle as Cycle & { expected_harvest_at?: string })
    .expected_harvest_at;
  const latestBiomass = series(p.rows, "biomass").at(-1);
  const latestHeight = series(p.rows, "plant_height").at(-1);

  return (
    <>
      <section className="glass field-card harvest">
        <div>
          <small>
            <TrendingUp size={14} /> {t("Harvest outlook")}
          </small>
          <h2>{p.cycle.crop}</h2>
          <p>
            {t("Expected harvest")}: <DateText date={harvest} />
            {p.cycle.plant_count ? ` · ${p.cycle.plant_count} ${t("plants")}` : ""}
          </p>
        </div>
        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
          <Reading
            label="Latest measured biomass"
            value={
              latestBiomass
                ? `${latestBiomass.value_num} ${latestBiomass.unit || "g"}`
                : null
            }
          />
          <Reading
            label="Latest plant height"
            value={
              latestHeight
                ? `${latestHeight.value_num} ${latestHeight.unit || "cm"}`
                : null
            }
          />
        </div>
      </section>

      <div className="field-columns">
        <Chart rows={p.rows} k="plant_height" />
        <Chart rows={p.rows} k="biomass" />
      </div>

      <section className="glass field-card">
        <h2>{t("Scientific biomass forecast")}</h2>
        {supported ? (
          <>
            <p className="muted-note">
              {t(
                "Uses the validated Ridge Regression model trained on hydroponic Red Batavia lettuce. Fresh plant biomass and saleable harvested produce are tracked separately.",
              )}
            </p>
            <button
              className="forest-button"
              disabled={a.busy}
              onClick={() =>
                void a.run(async () =>
                  set(
                    await request<Forecast>("/predictions/yield", {
                      method: "POST",
                      data: { farm_id: p.farm.id, cycle_id: p.cycle.id },
                    }),
                  ),
                )
              }
            >
              {t("Run biomass forecast")}
            </button>
          </>
        ) : (
          <Notice>
            {t(
              "This prediction model is validated only for hydroponic Red Batavia lettuce and does not fabricate predictions for other crops. Review your actual recorded plant height and biomass curves above.",
            )}
          </Notice>
        )}

        {forecast && (
          <div style={{ marginTop: "14px" }}>
            <div className="dash-metrics">
              <Reading
                label="Estimated biomass"
                value={
                  forecast.biomass_value == null
                    ? null
                    : `${forecast.biomass_value} ${forecast.biomass_unit || "g"}`
                }
              />
              <Reading
                label="Projected total fresh biomass"
                value={
                  forecast.projected_total_fresh_kg != null
                    ? `${forecast.projected_total_fresh_kg} kg`
                    : "—"
                }
              />
            </div>
            <p className="muted-note">
              {t("Fresh biomass and saleable harvest are different quantities.")}
            </p>
            {forecast.limitations?.map((v) => (
              <p key={v} className="muted-note">
                • {v}
              </p>
            ))}
          </div>
        )}
        {a.message && <p>{t(a.message)}</p>}
      </section>
    </>
  );
}

/* ───────────────────────── WRAPPER & HISTORY WINDOW ───────────────────────── */

export default function CropIntelligence({
  page,
  farm,
}: {
  page: string;
  farm: Farm;
}) {
  const { t } = useLang();
  const cycles = useResource<Cycle[]>("/farms/" + farm.id + "/cycles");
  const [id, set] = useState("");
  const cycle = cycles.data?.find((c) => c.id === id) || cycles.data?.[0];
  return (
    <>
      <QueryState q={cycles} />
      {cycle ? (
        <>
          <label className="field short">
            {t("Crop cycle")}
            <select value={cycle.id} onChange={(e) => set(e.target.value)}>
              {cycles.data!.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.crop} · {c.planted_at?.slice(0, 10) || t(c.status)}
                </option>
              ))}
            </select>
          </label>
          <CyclePanel key={cycle.id + page} farm={farm} cycle={cycle} page={page} />
        </>
      ) : (
        cycles.data && (
          <Link className="forest-button" to="/farms">
            {t("Register crop cycle")}
          </Link>
        )
      )}
    </>
  );
}

function CyclePanel({
  farm,
  cycle,
  page,
}: {
  farm: Farm;
  cycle: Cycle;
  page: string;
}) {
  const { t } = useLang();
  const history = useCycleHistory(farm.id, cycle.id);
  const refs = useResource<Target[]>(
    ["growthsense", "cropguard"].includes(page)
      ? "/crop-profiles?" +
          query({ crop: cycle.crop.toLowerCase(), system: farm.system_type })
      : null,
  );
  const [range, set] = useState("all");
  const [from, start] = useState("");
  const [to, end] = useState("");
  const all = history.data || [];
  const last = all.at(-1)?.observed_at;
  const lower =
    range === "all"
      ? null
      : range === "custom"
        ? from || null
        : last
          ? new Date(Date.parse(day(last)) - (Number(range) - 1) * 86400000)
              .toISOString()
              .slice(0, 10)
          : null;
  const rows = all.filter(
    (r) =>
      (!lower || day(r.observed_at) >= lower) &&
      (range !== "custom" || !to || day(r.observed_at) <= to),
  );
  const props = { farm, cycle, rows, targets: refs.data || [] };
  const prompt = t(questions[page] || "Explain my latest readings.");
  const latest = rows.at(-1);
  return (
    <>
      <div className="history-controls">
        <label>
          {t("Historical window")}{" "}
          <select value={range} onChange={(e) => set(e.target.value)}>
            {[
              ["all", "Complete crop cycle"],
              ["7", "Last 7 recorded days"],
              ["14", "Last 14 recorded days"],
              ["30", "Last 30 recorded days"],
              ["custom", "Custom date range"],
            ].map(([k, l]) => (
              <option key={k} value={k}>
                {t(l)}
              </option>
            ))}
          </select>
        </label>
        {range === "custom" && (
          <>
            <input
              type="date"
              aria-label={t("From")}
              value={from}
              max={to || undefined}
              onChange={(e) => start(e.target.value)}
            />
            <input
              type="date"
              aria-label={t("To")}
              value={to}
              min={from || undefined}
              onChange={(e) => end(e.target.value)}
            />
          </>
        )}
        {rows.length > 0 && (
          <small>
            <DateText date={rows[0].observed_at} /> –{" "}
            <DateText date={latest?.observed_at} /> ({rows.length} {t("readings")})
          </small>
        )}
        <Link
          to="/copilot"
          state={{
            farmId: farm.id,
            cycleId: cycle.id,
            prompt:
              prompt +
              " " +
              cycle.crop +
              (latest ? " · " + day(latest.observed_at) : ""),
          }}
        >
          {t("Ask AgriCopilot")} ↗
        </Link>
      </div>
      <QueryState q={history} />
      <QueryState q={refs} />
      {page === "growthsense" ? (
        <Growth {...props} />
      ) : page === "cropguard" ? (
        <Guard {...props} />
      ) : page === "yield" ? (
        <Yield {...props} />
      ) : page === "optimizer" ? (
        <AquaPanel {...props} />
      ) : (
        <LabPanel {...props} />
      )}
    </>
  );
}
