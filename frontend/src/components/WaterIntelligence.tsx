import {
  lazy,
  Suspense,
  useId,
  useMemo,
  useState,
  type FormEvent,
} from "react";
import {
  ArrowRight,
  Droplets,
  FlaskConical,
  RotateCcw,
  Waves,
} from "lucide-react";
import i18n, { useLang } from "../locales";
import { query, request, useResource } from "../services/client";
import type { Cycle, Farm, Observation } from "../services/models";
import { QueryState, useAction } from "./FieldUI";
import words from "../locales/water-intelligence.json";
import "./water-intelligence.css";

for (const [index, lang] of ["en", "hi", "ar"].entries()) {
  i18n.addResourceBundle(
    lang,
    "translation",
    Object.fromEntries(
      Object.entries(words).map(([key, translations]) => [
        key,
        index ? translations[index - 1] : key,
      ]),
    ),
    true,
    false,
  );
}

const Plot = lazy(() => import("./SensorPlot"));
type Props = {
  farm: Farm & {
    capacity_l?: number | null;
    water_price_per_l?: number | null;
    water_source_type?: string | null;
  };
  cycle: Cycle;
  rows: Observation[];
};
type Balance = {
  status: string;
  freshwater_in_l: number | null;
  recovered_l: number | null;
  discharged_l: number | null;
  unaccounted_loss_l?: number | null;
  nutrient_product_g: number | null;
  water_cost: number | null;
  water_l_per_kg: number | null;
};
type Snapshot = { as_of?: string; resources?: Balance };
type Candidate = {
  estimated_water_l: number;
  estimated_water_cost: number | null;
  currency: string;
  target_ec_ms_cm: number;
  target_water_temp_c: number;
  target_ph: number;
};
type Optimization = {
  status: string;
  feasible_count?: number;
  candidates: Candidate[];
};
type Simulation = {
  status: string;
  scenario_validity: string;
  violations: string[];
  model_version: string | null;
  baseline: {
    yield_kg: number | null;
    water_l: number | null;
    water_cost: number | null;
  };
  candidate: {
    water_budget_l: number;
    water_price_per_l: number | null;
    max_budget_cost: number | null;
    target_ec_ms_cm: number | null;
    target_water_temp_c: number | null;
    currency: string;
  };
};

const historyMetrics = [
  ["reservoir_volume_current", "Reservoir volume"],
  ["water_added", "Water added"],
  ["water_recovered", "Water recovered"],
  ["water_discharged", "Water discharged"],
  ["nutrients_added", "Nutrients added"],
  ["ec", "Electrical conductivity"],
  ["tds", "Dissolved solids"],
  ["dissolved_oxygen", "Dissolved oxygen"],
] as const;

function measured(rows: Observation[], parameter: string) {
  return rows
    .filter(
      (row) =>
        row.parameter === parameter &&
        row.data_mode === "live" &&
        row.quality_state === "confirmed" &&
        row.value_num != null &&
        Number.isFinite(row.value_num) &&
        Number.isFinite(Date.parse(row.observed_at)),
    )
    .sort((a, b) => Date.parse(a.observed_at) - Date.parse(b.observed_at));
}

function display(value: number | null | undefined, lang: string, unit = "") {
  return value == null || !Number.isFinite(value)
    ? "—"
    : new Intl.NumberFormat(lang, { maximumFractionDigits: 3 }).format(value) +
        (unit ? " " + unit : "");
}

function Tank({
  volume,
  capacity,
}: {
  volume?: number | null;
  capacity?: number | null;
}) {
  const { lang, t } = useLang();
  const id = useId().replace(/:/g, "");
  const ratio =
    volume != null && capacity != null && capacity > 0
      ? volume / capacity
      : null;
  const top = 117 - Math.max(0, Math.min(1, ratio ?? 0)) * 81;
  return (
    <div className="wi-tank">
      <div>
        <small>
          <Waves size={16} />
          {t("Reservoir volume")}
        </small>
        <strong dir="auto">{display(volume, lang, "L")}</strong>
        <span>
          {t("Registered capacity")} · <bdi>{display(capacity, lang, "L")}</bdi>
        </span>
        <span>
          {ratio == null
            ? t("Fill fraction unavailable")
            : display(ratio * 100, lang, "%") + " · " + t("Tank level")}
        </span>
      </div>
      <svg viewBox="0 0 190 150" aria-hidden="true">
        <defs>
          <linearGradient id={id + "liquid"} x2="0" y2="1">
            <stop stopColor="#a2efcc" />
            <stop offset="1" stopColor="#247e73" />
          </linearGradient>
          <clipPath id={id + "tank"}>
            <path d="M40 36q45-17 90 0v82q-45 23-90 0Z" />
          </clipPath>
        </defs>
        <path
          d="M18 60h22m91 46h29q6 0 6-6V74h16"
          stroke="#8fae9c"
          strokeWidth="5"
          fill="none"
        />
        <path
          d="M40 36q45-17 90 0v82q-45 23-90 0Z"
          fill="#adc6b5"
          fillOpacity=".1"
          stroke="#bed5c0"
        />
        {ratio != null && ratio > 0 && (
          <g clipPath={"url(#" + id + "tank)"}>
            <path
              fill={"url(#" + id + "liquid)"}
              opacity=".8"
              d={`M37 ${top}q47 20 96 0v100H37Z`}
            />
            <ellipse
              cx="85"
              cy={top}
              rx="46"
              ry="9"
              fill="#8adabf"
              stroke="#c2f3d7"
              strokeWidth="1.15"
            />
          </g>
        )}
        <ellipse
          cx="85"
          cy="36"
          rx="45"
          ry="10"
          stroke="#d6e4d2"
          fill="#bacfc0"
          fillOpacity=".12"
        />
        {[46, 60, 74, 88, 102, 116].map((y) => (
          <path key={y} d={`M44 ${y}h7`} stroke="#ccddcd" strokeWidth=".85" />
        ))}
        <path
          d="M42 125q43 20 86 0"
          stroke="#768f81"
          fill="none"
          strokeWidth="1.3"
        />
      </svg>
    </div>
  );
}

function History({ rows }: { rows: Observation[] }) {
  const { t, lang } = useLang();
  const [metric, setMetric] = useState("reservoir_volume_current");
  const samples = measured(rows, metric);
  const title = t(historyMetrics.find(([key]) => key === metric)![1]);
  return (
    <section className="wi-card">
      <header>
        <h3>{t("Water history")}</h3>
        <select
          aria-label={t("History metric")}
          value={metric}
          onChange={(e) => setMetric(e.target.value)}
        >
          {historyMetrics.map(([key, label]) => (
            <option key={key} value={key}>
              {t(label)}
            </option>
          ))}
        </select>
      </header>
      {samples.length > 1 ? (
        <Suspense fallback={<p>{t("Loading…")}</p>}>
          <Plot
            data={samples.map((s) => ({
              x: new Date(s.observed_at).toLocaleString(lang),
              value: s.value_num!,
            }))}
            series={[{ key: "value", label: title, color: "#328272" }]}
            unit="L"
            type={metric === "reservoir_volume_current" ? "area" : "bar"}
            height={180}
          />
        </Suspense>
      ) : samples.length ? (
        <p className="wi-single">
          {display(samples[0].value_num, lang, "L")}
          <small>{new Date(samples[0].observed_at).toLocaleString(lang)}</small>
        </p>
      ) : (
        <p className="wi-empty">
          {t("No confirmed readings for this metric in the selected period.")}
        </p>
      )}
    </section>
  );
}

function Figures({ data }: { data: [string, string][] }) {
  const { t } = useLang();
  return (
    <dl className="wi-figures">
      {data.map(([label, value]) => (
        <div key={label}>
          <dt>{t(label)}</dt>
          <dd>
            <bdi>{value}</bdi>
          </dd>
        </div>
      ))}
    </dl>
  );
}

function Aqua({ farm, cycle, rows }: Props) {
  const { t, lang } = useLang();
  const path =
    "/analytics/latest?" + query({ farm_id: farm.id, cycle_id: cycle.id });
  const snapshot = useResource<Snapshot>(path);
  const [refreshed, setRefreshed] = useState<Snapshot>();
  const action = useAction();
  const active = refreshed ?? snapshot.data;
  const balance =
    active?.resources?.status === "ok" ? active.resources : undefined;
  const latest = measured(rows, "reservoir_volume_current").at(-1);
  return (
    <div className="wi-layout">
      <section className="wi-card">
        <header>
          <h3>{t("Reservoir & supply")}</h3>
          <Droplets aria-hidden="true" size={19} />
        </header>
        <Tank volume={latest?.value_num} capacity={farm.capacity_l} />
        <small>
          {farm.water_source_type && (
            <span>
              {t("Water source")}: <b>{t(farm.water_source_type)}</b> ·{" "}
            </span>
          )}
          {latest
            ? new Date(latest.observed_at).toLocaleString(lang)
            : t("No confirmed reservoir reading in this period.")}
        </small>
      </section>
      <History rows={rows} />
      <section className="wi-card wi-full">
        <header>
          <div>
            <h3>{t("Cycle water ledger")}</h3>
            <small>
              {t("Whole crop cycle")}
              {active?.as_of &&
                " · " + new Date(active.as_of).toLocaleString(lang)}
            </small>
          </div>
          <button
            className="quiet-button"
            disabled={action.busy}
            onClick={() =>
              void action.run(async () => {
                setRefreshed(
                  await request<Snapshot>("/analytics/run", {
                    method: "POST",
                    data: { farm_id: farm.id, cycle_id: cycle.id },
                  }),
                );
              })
            }
          >
            <RotateCcw size={14} />
            {t(action.busy ? "Loading…" : "Update ledger")}
          </button>
        </header>
        {!refreshed && <QueryState q={snapshot} />}
        <Figures
          data={[
            ["Water added", display(balance?.freshwater_in_l, lang, "L")],
            ["Water recovered", display(balance?.recovered_l, lang, "L")],
            ["Water discharged", display(balance?.discharged_l, lang, "L")],
            [
              "Nutrients added",
              display(balance?.nutrient_product_g, lang, "g"),
            ],
            ["Water per kilogram", display(balance?.water_l_per_kg, lang, "L/kg")],
            ["Unaccounted water loss", display(balance?.unaccounted_loss_l, lang, "L")],
            ["Water cost", display(balance?.water_cost, lang, farm.currency)],
          ]}
        />
        {balance?.unaccounted_loss_l != null && balance.unaccounted_loss_l < 0 && (
          <p className="wi-warning">
            {t("Water balance flag: negative unaccounted loss suggests unrecorded additions or reservoir sensor drift.")}
          </p>
        )}
        <small style={{ display: "block", marginTop: "6px" }}>
          {t("Total water added includes top-ups and evapotranspiration losses, not solely plant uptake.")}
        </small>
        {!balance && (
          <p>
            {t("Update the ledger after recording water or nutrient events.")}
          </p>
        )}
        {action.message && <p role="alert">{t(action.message)}</p>}
      </section>
      <section className="wi-card wi-full">
        <header>
          <div>
            <h3>{t("Mineral & nutrient composition")}</h3>
            <small>{t("Measured concentrations vs illustrative hydroponic targets")}</small>
          </div>
          <FlaskConical aria-hidden="true" size={19} />
        </header>
        <Figures
          data={[
            ["Nitrogen (N)", display(measured(rows, "n").at(-1)?.value_num, lang, "mg/L")],
            ["Phosphorus (P)", display(measured(rows, "p").at(-1)?.value_num, lang, "mg/L")],
            ["Potassium (K)", display(measured(rows, "k").at(-1)?.value_num, lang, "mg/L")],
            ["Calcium (Ca)", display(measured(rows, "ca").at(-1)?.value_num, lang, "mg/L")],
            ["Magnesium (Mg)", display(measured(rows, "mg").at(-1)?.value_num, lang, "mg/L")],
            ["Sulfur (S)", display(measured(rows, "s").at(-1)?.value_num, lang, "mg/L")],
            ["Dissolved oxygen", display(measured(rows, "dissolved_oxygen").at(-1)?.value_num, lang, "mg/L")],
          ]}
        />
      </section>
      <ScenarioForm {...{ farm, cycle, rows }} kind="optimize" />
    </div>
  );
}

type Inputs = {
  budget: string;
  count: string;
  price: string;
  ec: string;
  temperature: string;
};
function startingInputs({ farm, cycle, rows }: Props): Inputs {
  const value = (v?: number | null) => (v == null ? "" : String(v));
  const target = (key: string, digits: number) => {
    const reading = measured(rows, key).at(-1)?.value_num;
    return reading == null ? "" : String(Number(reading.toFixed(digits)));
  };
  return {
    budget: "",
    count: value(cycle.plant_count),
    price: value(farm.water_price_per_l),
    ec: target("ec", 2),
    temperature: target("water_temp", 1),
  };
}

function Control({
  label,
  unit,
  value,
  change,
  range,
  step = "any",
  required = true,
  min = 0,
}: {
  label: string;
  unit?: string;
  value: string;
  change: (v: string) => void;
  range?: [number, number];
  step?: string;
  required?: boolean;
  min?: number;
}) {
  const { t } = useLang(),
    inputId = useId();
  return (
    <div className="wi-control">
      <label htmlFor={inputId}>
        {t(label)}{" "}
        {unit && (
          <small>
            <bdi>{unit}</bdi>
          </small>
        )}
      </label>
      <div>
        {range && (
          <input
            type="range"
            aria-label={t(label)}
            min={Math.min(range[0], value ? Number(value) : range[0])}
            max={Math.max(range[1], value ? Number(value) : range[1])}
            step={step}
            value={value || range[0]}
            onChange={(e) => change(e.target.value)}
          />
        )}
        <input
          id={inputId}
          type="number"
          step={step}
          min={min}
          value={value}
          required={required}
          onChange={(e) => change(e.target.value)}
          placeholder="—"
        />
      </div>
    </div>
  );
}

type SavedRun = { result: Simulation; at: string };
function ScenarioForm(props: Props & { kind: "optimize" | "run" }) {
  const { farm, cycle, kind } = props,
    { t, lang } = useLang(),
    action = useAction();
  const lab = kind === "run";
  const baseline = useMemo(
    () => startingInputs(props),
    [props.farm, props.cycle, props.rows],
  );
  const [edits, setEdits] = useState<Partial<Inputs>>({});
  const inputs = { ...baseline, ...edits };
  const [optimized, setOptimized] = useState<{
    result: Optimization;
    budget: number;
    count: number;
  }>();
  const [choice, setChoice] = useState(0);
  const [runs, setRuns] = useState<SavedRun[]>([]),
    [selected, setSelected] = useState(0);
  const update = (key: keyof Inputs) => (value: string) =>
    setEdits((prev) => ({ ...prev, [key]: value }));
  async function submit(e: FormEvent) {
    e.preventDefault();
    await action.run(async () => {
      const data = {
        farm_id: farm.id,
        cycle_id: cycle.id,
        crop: cycle.crop,
        system_type: farm.system_type,
        plant_count: Number(inputs.count),
        water_budget_l: Number(inputs.budget),
        ...(inputs.price !== ""
          ? { water_price_per_l: Number(inputs.price) }
          : {}),
        ...(lab
          ? {
              target_ec_ms_cm: Number(inputs.ec),
              target_water_temp_c: Number(inputs.temperature),
            }
          : {}),
      };
      if (lab) {
        const result = await request<Simulation>("/scenarios/run", {
          method: "POST",
          data,
        });
        setRuns((prev) => [{ result, at: new Date().toISOString() }, ...prev]);
        setSelected(0);
      } else {
        const result = await request<Optimization>("/scenarios/optimize", {
          method: "POST",
          data,
        });
        setOptimized({
          result,
          budget: data.water_budget_l,
          count: data.plant_count,
        });
        setChoice(0);
      }
    });
  }
  const candidate = optimized?.result.candidates[choice];
  const labRun = runs[selected]?.result;
  return (
    <>
      <section className="wi-card">
        <header>
          <h3>{t(lab ? "Scenario workbench" : "Water budget planner")}</h3>
          {lab ? <FlaskConical size={19} /> : <Droplets size={19} />}
        </header>
        {lab && (
          <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "10px" }}>
            {[
              ["Reduced water (-25%)", { budget: String(Math.round((Number(inputs.count || 100) * 3.5) * 0.75)) }],
              ["More plants (+50%)", { count: String(Math.round(Number(inputs.count || 100) * 1.5)) }],
              ["Hot weather (+4 °C)", { temperature: String(Number(inputs.temperature || 21) + 4) }],
              ["Higher water cost (2×)", { price: String((Number(inputs.price || 0.01) * 2).toFixed(3)) }],
            ].map(([label, patch]) => (
              <button
                key={String(label)}
                type="button"
                className="quiet-button"
                style={{ fontSize: "12px", padding: "5px 10px" }}
                onClick={() => setEdits((prev) => ({ ...prev, ...(patch as Partial<Inputs>) }))}
              >
                {t(String(label))}
              </button>
            ))}
          </div>
        )}
        <form onSubmit={submit} className="wi-form">
          <Control
            label="Water budget"
            unit="L"
            value={inputs.budget}
            change={update("budget")}
            step=".1"
            range={[0, Math.max(100, Number(inputs.count) * 8)]}
          />
          <div className="wi-pair">
            <Control
              label="Plant count"
              value={inputs.count}
              change={update("count")}
              min={1}
              step="1"
            />
            <Control
              label="Water price"
              unit={farm.currency + "/L"}
              value={inputs.price}
              change={update("price")}
              required={false}
            />
          </div>
          {lab && (
            <>
              <Control
                label="Target EC"
                unit="mS/cm"
                value={inputs.ec}
                change={update("ec")}
                range={[0, 5]}
                step=".01"
              />
              <Control
                label="Target solution temperature"
                unit="°C"
                value={inputs.temperature}
                change={update("temperature")}
                range={[0, 40]}
                step=".1"
                min={-10}
              />
            </>
          )}
          <div className="wi-actions">
            <button
              type="submit"
              className="forest-button"
              disabled={action.busy}
            >
              {t(
                action.busy
                  ? "Loading…"
                  : lab
                    ? "Run simulation"
                    : "Find operating plans",
              )}
              <ArrowRight size={15} />
            </button>
            <button
              type="button"
              className="quiet-button"
              disabled={action.busy}
              onClick={() => setEdits({})}
            >
              {t("Reset inputs")}
            </button>
          </div>
          {action.message && <p role="alert">{t(action.message)}</p>}
        </form>
      </section>
      <section className="wi-card wi-result" aria-live="polite">
        <header>
          <h3>{t(lab ? "Scenario comparison" : "Operating plans")}</h3>
        </header>
        {lab && labRun ? (
          <>
            {runs.length > 1 && (
              <select
                aria-label={t("Session runs")}
                value={selected}
                onChange={(e) => setSelected(Number(e.target.value))}
              >
                {runs.map((r, i) => (
                  <option key={r.at + i} value={i}>
                    {t("Run")} {runs.length - i} ·{" "}
                    {new Date(r.at).toLocaleTimeString(lang)} ·{" "}
                    {display(r.result.candidate.water_budget_l, lang, "L")}
                  </option>
                ))}
              </select>
            )}
            <span className="wi-note">
              {t(
                labRun.status === "reference_estimate"
                  ? "Reference estimate"
                  : "Illustrative simulation",
              )}
            </span>
            <div className="wi-compare">
              <div>
                <small>{t("Cycle water recorded")}</small>
                <strong>{display(labRun.baseline.water_l, lang, "L")}</strong>
              </div>
              <ArrowRight size={18} />
              <div>
                <small>{t("Proposed budget")}</small>
                <strong>
                  {display(labRun.candidate.water_budget_l, lang, "L")}
                </strong>
              </div>
            </div>
            <Figures
              data={[
                [
                  "Recorded water cost",
                  display(
                    labRun.baseline.water_l == null
                      ? null
                      : labRun.baseline.water_cost,
                    lang,
                    farm.currency,
                  ),
                ],
                [
                  "Maximum budget cost",
                  display(
                    labRun.candidate.max_budget_cost,
                    lang,
                    farm.currency,
                  ),
                ],
                [
                  "Target EC",
                  display(labRun.candidate.target_ec_ms_cm, lang, "mS/cm"),
                ],
                [
                  "Target solution temperature",
                  display(labRun.candidate.target_water_temp_c, lang, "°C"),
                ],
                [
                  "Baseline yield estimate",
                  display(labRun.baseline.yield_kg, lang, "kg"),
                ],
              ]}
            />
            <p className={labRun.violations.length ? "wi-warning" : ""}>
              {t(
                labRun.scenario_validity === "constraint_violation"
                  ? "One or more proposed settings exceed the crop reference range."
                  : "The engine found no reported crop constraint violations.",
              )}
            </p>
            {labRun.violations.map((v, i) => (
              <p key={i} className="wi-detail">
                {t(
                  v.includes("EC")
                    ? "Target EC"
                    : "Target solution temperature",
                )}{" "}
                · {t("Outside reference range")}{" "}
                <bdi>{v.match(/\[[^\]]+\]/)?.[0]}</bdi>
              </p>
            ))}
            <small>
              {t(
                "The budget cost is water budget multiplied by price. Cooling energy is excluded.",
              )}
            </small>
          </>
        ) : !lab && optimized ? (
          <>
            {candidate ? (
              <>
                <label className="wi-control">
                  {t("Ranked plan")}
                  <select
                    value={choice}
                    onChange={(e) => setChoice(Number(e.target.value))}
                  >
                    {optimized.result.candidates.map((c, i) => (
                      <option key={i} value={i}>
                        {t("Plan")} {i + 1} ·{" "}
                        {display(c.estimated_water_l, lang, "L")} ·{" "}
                        {display(c.target_ec_ms_cm, lang, "mS/cm")}
                      </option>
                    ))}
                  </select>
                </label>
                <span className="wi-note">{t("Reference estimate")}</span>
                <div className="wi-budget">
                  <strong>
                    {display(candidate.estimated_water_l, lang, "L")}
                  </strong>
                  <span> / {display(optimized.budget, lang, "L")}</span>
                </div>
                <progress
                  aria-label={t("Estimated water against budget")}
                  value={candidate.estimated_water_l}
                  max={Math.max(optimized.budget, 1)}
                />
                <Figures
                  data={[
                    [
                      "Estimated water cost",
                      display(
                        candidate.estimated_water_cost,
                        lang,
                        candidate.currency,
                      ),
                    ],
                    [
                      "Target EC",
                      display(candidate.target_ec_ms_cm, lang, "mS/cm"),
                    ],
                    ["Target pH", display(candidate.target_ph, lang)],
                    [
                      "Target solution temperature",
                      display(candidate.target_water_temp_c, lang, "°C"),
                    ],
                  ]}
                />
              </>
            ) : (
              <p className="wi-warning">
                {t("No operating plan fits this water budget.")}
              </p>
            )}
            <small>
              {t("Engine demand assumption")} ·{" "}
              {display(
                farm.system_type === "hydroponics" ? 3.5 : 1.5,
                lang,
                "L",
              )}{" "}
              × {display(optimized.count, lang)} {t("plants")}.{" "}
              {t("Cooling energy is excluded.")}
            </small>
          </>
        ) : (
          <div className="wi-wait">
            <span aria-hidden="true">{lab ? <FlaskConical /> : <Waves />}</span>
            <p>
              {t(
                lab
                  ? "Run a scenario to compare the proposed budget with cycle records."
                  : "Enter a water budget to compare operating plans for this crop cycle.",
              )}
            </p>
          </div>
        )}
      </section>
    </>
  );
}

export function AquaPanel(props: Props) {
  return <Aqua key={props.farm.id + props.cycle.id} {...props} />;
}
export function LabPanel(props: Props) {
  const { t, lang } = useLang();
  return (
    <div className="wi-layout">
      <section className="wi-card wi-full">
        <header>
          <div>
            <h3>{t("Measured baseline")}</h3>
            <small>{t("Hypothetical software simulation — does not control physical farm equipment")}</small>
          </div>
          <small>{t("Selected period")}</small>
        </header>
        <Figures
          data={[
            [
              "Electrical conductivity",
              display(
                measured(props.rows, "ec").at(-1)?.value_num,
                lang,
                "mS/cm",
              ),
            ],
            [
              "Solution temperature",
              display(
                measured(props.rows, "water_temp").at(-1)?.value_num,
                lang,
                "°C",
              ),
            ],
            [
              "Reservoir volume",
              display(
                measured(props.rows, "reservoir_volume_current").at(-1)
                  ?.value_num,
                lang,
                "L",
              ),
            ],
            ["Plant count", display(props.cycle.plant_count, lang)],
          ]}
        />
      </section>
      <ScenarioForm
        key={props.farm.id + props.cycle.id}
        {...props}
        kind="run"
      />
    </div>
  );
}
