import Community from "./Community";
import { lazy, Suspense, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { useFieldContext } from "../components/FieldContext";
import { useLang } from "../locales";
import { useResource, request, query } from "../services/client";
import {
  DataView,
  Field,
  NoFarm,
  Notice,
  QueryState,
  useAction,
} from "../components/FieldUI";
import { navigation } from "../components/routes";
import {
  metrics,
  type Cycle,
  type Farm,
  type Observation,
  type Analysis,
} from "../services/models";
import { logout } from "../services/session";
import Language from "../components/Language";
import DataEntry from "./Records";
const Plot = lazy(() => import("../components/SensorPlot"));
const values = (f: HTMLFormElement) =>
  Object.fromEntries(new FormData(f).entries()) as Record<string, string>;
export default function Tools({ page }: { page: string }) {
  const { t } = useLang(),
    { farm } = useFieldContext();
  let view;
  switch (page) {
    case "farms":
      view = <Farms />;
      break;
    case "settings":
      view = <Settings />;
      break;
    case "community":
      view = <Community />;
      break;
    case "portfolio":
      view = <Portfolio />;
      break;
    case "govsight":
    case "geosense":
      view = <Regional gov={page === "govsight"} />;
      break;
    default:
      view = !farm ? (
        <NoFarm />
      ) : page === "datasets" ? (
        <DataEntry farm={farm} />
      ) : page === "alerts" ? (
        <Alerts farm={farm} />
      ) : page === "analytics" || page === "reports" ? (
        <History farm={farm} report={page === "reports"} />
      ) : (
        <Engine page={page} farm={farm} />
      );
  }
  return (
    <>
      <div className="field-title">
        <div>
          <small>
            <i />
            maá¸¥á¹£Å«l
          </small>
          <h1>{t(navigation.find(([p]) => p === page)?.[1] || page)}</h1>
        </div>
      </div>
      {view}
    </>
  );
}
function Farms() {
  const { farm, selectFarm } = useFieldContext(),
    { t } = useLang(),
    cache = useQueryClient(),
    act = useAction(),
    cycles = useResource<Cycle[]>(
      farm ? "/farms/" + farm.id + "/cycles" : null,
    );
  async function submit(e: FormEvent<HTMLFormElement>, cycle: boolean) {
    e.preventDefault();
    const form = e.currentTarget,
      v = values(form);
    await act.run(async () => {
      if (cycle && farm) {
        await request("/farms/" + farm.id + "/cycles", {
          method: "POST",
          data: {
            crop: v.crop.trim(),
            cultivar: v.cultivar || undefined,
            plant_count: v.count ? Number(v.count) : undefined,
            planted_at: v.date || undefined,
          },
        });
      } else {
        const f = await request<Farm>("/farms", {
          method: "POST",
          data: {
            name: v.name.trim(),
            system_type: v.system,
            city: v.city,
            region: v.region,
            area_m2: v.area ? Number(v.area) : undefined,
            water_source_type: v.water,
            country: v.country.toUpperCase(),
            currency: v.currency.toUpperCase(),
          },
        });
        selectFarm(f.id);
      }
      await cache.invalidateQueries({ queryKey: ["api"] });
      form.reset();
      act.setMessage("Saved");
    });
  }
  return (
    <>
      <div className="field-columns">
        <section className="glass field-card">
          <h2>{t("Add farm")}</h2>
          <form onSubmit={(e) => void submit(e, false)}>
            <Field name="name" label="Farm name" />
            <label className="field">
              {t("Cultivation method")}
              <select name="system">
                <option value="hydroponics">{t("Hydroponics")}</option>
                <option value="aeroponics">{t("Aeroponics")}</option>
              </select>
            </label>
            <div className="form-pair">
              <Field name="country" label="Country code" value="SA" />
              <Field name="currency" label="Currency" value="SAR" />
              <Field name="city" label="City" />
              <Field name="region" label="Region" required={false} />
            </div>
            <Field
              name="area"
              label="Cultivated area"
              type="number"
              unit="mÂ²"
              required={false}
            />
            <Field name="water" label="Water source" required={false} />
            <button disabled={act.busy} className="forest-button">
              {t("Add farm")}
            </button>
          </form>
        </section>
        {farm && (
          <section className="glass field-card">
            <h2>{t("Crop cycles")}</h2>
            <p>{farm.name}</p>
            <QueryState q={cycles} />
            {cycles.data?.map((c) => (
              <p className="metric-row" key={c.id}>
                {c.crop}
                <b>{c.planted_at?.slice(0, 10) || t(c.status)}</b>
              </p>
            ))}
            <form onSubmit={(e) => void submit(e, true)}>
              <Field name="crop" label="Crop" />
              <Field name="cultivar" label="Cultivar" required={false} />
              <Field
                name="count"
                label="Plant count"
                type="number"
                required={false}
              />
              <Field
                name="date"
                label="Planting date"
                type="date"
                required={false}
              />
              <button className="forest-button" disabled={act.busy}>
                {t("Register crop cycle")}
              </button>
            </form>
          </section>
        )}
      </div>
      {act.message && <Notice>{t(act.message)}</Notice>}
    </>
  );
}
function Settings() {
  const { profile } = useFieldContext(),
    { lang, t } = useLang(),
    a = useAction(),
    cache = useQueryClient();
  return (
    <section className="glass field-card narrow">
      <h2>{t("Profile")}</h2>
      <p dir="auto">{profile.email}</p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const d = values(e.currentTarget);
          void a.run(async () => {
            await request("/me", {
              method: "PATCH",
              data: { full_name: d.name.trim(), preferred_language: lang },
            });
            await cache.invalidateQueries({ queryKey: ["api"] });
            a.setMessage("Saved");
          });
        }}
      >
        <Field name="name" label="Name" value={profile.full_name || ""} />
        <Language />
        <button className="forest-button" disabled={a.busy}>
          {t("Save preferences")}
        </button>
      </form>
      <p role="status">{t(a.message)}</p>
      <button className="quiet-button" onClick={() => void logout()}>
        {t("Log out")}
      </button>
    </section>
  );
}
function Engine({ page, farm }: { page: string; farm: Farm }) {
  const { t } = useLang(),
    action = useAction(),
    cycles = useResource<Cycle[]>("/farms/" + farm.id + "/cycles"),
    [id, choose] = useState(""),
    c = cycles.data?.find((v) => v.id === id) || cycles.data?.[0],
    q = query({ farm_id: farm.id, cycle_id: c?.id }),
    analysis = useResource<Analysis>(
      page === "cropguard" ? "/analytics/latest?" + q : null,
    ),
    profiles = useResource<unknown[]>(
      page === "growthsense" && c
        ? "/crop-profiles?" + query({ crop: c.crop, system: farm.system_type })
        : null,
    ),
    [result, setResult] = useState<unknown>(null),
    cache = useQueryClient();
  function run(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const v = values(e.currentTarget);
    void action.run(async () => {
      const data: Record<string, unknown> = {
        farm_id: farm.id,
        cycle_id: c?.id,
        crop: c?.crop,
        system_type: farm.system_type,
      };
      for (const k of [
        "water_budget_l",
        "water_price_per_l",
        "target_ec_ms_cm",
        "target_water_temp_c",
        "plant_count",
      ])
        if (v[k]) data[k] = Number(v[k]);
      setResult(
        await request(
          page === "yield"
            ? "/predictions/yield"
            : page === "farmlab"
              ? "/scenarios/run"
              : page === "optimizer"
                ? "/scenarios/optimize"
                : "/analytics/run",
          { method: "POST", data },
        ),
      );
      await cache.invalidateQueries({ queryKey: ["api"] });
    });
  }
  return (
    <div className="field-columns">
      <section className="glass field-card">
        <h2>{t("Crop cycle")}</h2>
        <QueryState q={cycles} />
        {cycles.data?.length ? (
          <select
            aria-label={t("Crop cycle")}
            value={c?.id}
            onChange={(e) => {
              choose(e.target.value);
              setResult(null);
            }}
          >
            {cycles.data.map((i) => (
              <option key={i.id} value={i.id}>
                {i.crop} Â· {i.planted_at?.slice(0, 10) || i.id.slice(0, 6)}
              </option>
            ))}
          </select>
        ) : (
          <Link to="/farms">{t("Register crop cycle")} â†—</Link>
        )}
        {page === "growthsense" ? (
          <p>{t("Published growing ranges by crop and stage.")}</p>
        ) : (
          <form onSubmit={run}>
            {(page === "optimizer" || page === "farmlab") && (
              <>
                <h3>{t("Scenario inputs")}</h3>
                <Field
                  name="water_budget_l"
                  label="Water budget"
                  type="number"
                  unit="L"
                />
                <Field
                  name="plant_count"
                  label="Plant count"
                  type="number"
                  value={c?.plant_count ?? undefined}
                />
                <Field
                  name="water_price_per_l"
                  label="Water price"
                  type="number"
                  unit={farm.currency + "/L"}
                  required={false}
                />
                {page === "farmlab" && (
                  <>
                    <Field
                      name="target_ec_ms_cm"
                      label="Target EC"
                      type="number"
                      unit="mS/cm"
                    />
                    <Field
                      name="target_water_temp_c"
                      label="Target solution temperature"
                      type="number"
                      unit="Â°C"
                    />
                  </>
                )}
              </>
            )}
            <button
              className="forest-button"
              disabled={action.busy || (!c && page !== "cropguard")}
            >
              {t(action.busy ? "Loadingâ€¦" : "Run analysis")}
            </button>
          </form>
        )}
        <p role="status">{t(action.message)}</p>
      </section>
      <section className="glass field-card">
        <h2>
          {t(page === "growthsense" ? "Regional reference data" : "Results")}
        </h2>
        <QueryState q={page === "growthsense" ? profiles : analysis} />
        <DataView
          value={
            page === "growthsense" ? profiles.data : (result ?? analysis.data)
          }
        />
      </section>
    </div>
  );
}
type Region = {
  id: string;
  name: string;
  name_ar: string;
  cities: {
    id: string;
    city: string;
    city_ar: string;
    longitude: number;
    latitude: number;
  }[];
};
function Regional({ gov }: { gov: boolean }) {
  const { t, lang } = useLang(),
    regions = useResource<Region[]>("/regions"),
    [id, select] = useState(""),
    [layer, setLayer] = useState("profile"),
    r = regions.data?.find((v) => v.id === id) || regions.data?.[0],
    details = useResource<unknown>(r ? "/regions/" + r.id + "/" + layer : null);
  return (
    <>
      <section className="glass field-card">
        <h2>{t("Regional reference data")}</h2>
        <p>
          {t(
            "Regional observations describe their published coverage. Farm measurements are recorded separately.",
          )}
        </p>
        <QueryState q={regions} />
        <div className="map-grid">
          <svg
            viewBox="0 0 540 340"
            role="img"
            aria-label={t("Regional stations")}
          >
            <defs>
              <pattern
                id="coords"
                width="32"
                height="32"
                patternUnits="userSpaceOnUse"
              >
                <path d="M32 0H0V32" fill="none" stroke="#b2c3af" />
              </pattern>
            </defs>
            <rect width="540" height="340" fill="url(#coords)" />
            {regions.data?.flatMap((reg) =>
              reg.cities.map((c) => (
                <g
                  key={c.id}
                  transform={
                    "translate(" +
                    (c.longitude - 34) * 23 +
                    " " +
                    (33 - c.latitude) * 19 +
                    ")"
                  }
                >
                  <circle
                    r={r?.id === reg.id ? 6 : 3}
                    fill={r?.id === reg.id ? "#236140" : "#7b9078"}
                  />
                  <title>{lang === "ar" ? c.city_ar : c.city}</title>
                </g>
              )),
            )}
          </svg>
          <div>
            <label className="field">
              {t("Region")}
              <select
                value={r?.id || ""}
                onChange={(e) => select(e.target.value)}
              >
                {regions.data?.map((v) => (
                  <option key={v.id} value={v.id}>
                    {lang === "ar" ? v.name_ar : v.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              {t("Layer")}
              <select value={layer} onChange={(e) => setLayer(e.target.value)}>
                {[
                  ["profile", "Profile"],
                  ["climate", "Climate"],
                  ["water-quality", "Water quality"],
                  ["air-quality", "Air quality"],
                ].map(([k, v]) => (
                  <option key={k} value={k}>
                    {t(v)}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
      </section>
      <section className="glass field-card">
        <QueryState q={details} />
        <DataView value={details.data} />
      </section>
      {gov && (
        <Notice>
          {t(
            "Government production and policy indicators await an authorized aggregate data service.",
          )}
        </Notice>
      )}
    </>
  );
}
function Portfolio() {
  const { farms, selectFarm } = useFieldContext(),
    { t } = useLang();
  return (
    <div className="field-columns">
      {farms.map((f) => (
        <section className="glass field-card" key={f.id}>
          <small>{t("Authorized farm")}</small>
          <h2>{f.name}</h2>
          <p>
            {f.city} Â· {t(f.system_type)}
          </p>
          <PortfolioFacts farm={f} />
          <Link to="/dashboard" onClick={() => selectFarm(f.id)}>
            {t("My dashboard")} â†—
          </Link>
        </section>
      ))}
    </div>
  );
}
function PortfolioFacts({ farm }: { farm: Farm }) {
  const {t}=useLang(),[cycle,choose]=useState(""),cycles=useResource<Cycle[]>("/farms/"+farm.id+"/cycles"),q=useResource<Analysis>("/analytics/latest?"+query({farm_id:farm.id,cycle_id:cycle}));

  return (
    <>
      <label className="field">{t("Compare crop cycles")}<select value={cycle} onChange={e=>choose(e.target.value)}><option value="">{t("Whole farm")}</option>{cycles.data?.map(c=><option value={c.id} key={c.id}>{c.crop} · {c.planted_at?.slice(0,10)||c.id.slice(0,6)}</option>)}</select></label>
      <QueryState q={q} />
      {[
        ["Crop health", q.data?.health?.score, "%"],
        ["Predicted harvest", q.data?.yield?.projected_total_fresh_kg, "kg"],
        ["Water per kilogram", q.data?.resources?.water_l_per_kg, "L/kg"],
      ].map(([k, v, u]) => (
        <div key={k} className="metric-row">
          {t(String(k))}
          <b>{v == null ? "â€”" : v + " " + u}</b>
        </div>
      ))}
    </>
  );
}
function Alerts({ farm }: { farm: Farm }) {
  const { t } = useLang(),
    q = useResource<
      {
        id: string;
        metric: string;
        status: string;
        severity: string;
        evidence_json: { message?: string };
      }[]
    >("/alerts?farm_id=" + farm.id),
    r = useResource<unknown[]>("/recommendations?farm_id=" + farm.id),
    a = useAction();
  return (
    <div className="field-columns">
      <section className="glass field-card">
        <h2>{t("Alerts")}</h2>
        <QueryState q={q} />
        {q.data?.map((v) => (
          <div key={v.id} className="alert-line">
            <strong>
              {t(v.severity)} Â· {t(v.metric)}
            </strong>
            <p>{v.evidence_json?.message}</p>
            {v.status === "active" ? (
              <button
                disabled={a.busy}
                onClick={() =>
                  void a.run(async () => {
                    await request("/alerts/" + v.id, {
                      method: "PATCH",
                      data: { status: "acknowledged" },
                    });
                    await q.refetch();
                  })
                }
              >
                {t("Acknowledge")}
              </button>
            ) : (
              t(v.status)
            )}
          </div>
        ))}
        {q.data?.length === 0 && <p>{t("No active alerts.")}</p>}
        <span role="status">{t(a.message)}</span>
      </section>
      <section className="glass field-card">
        <h2>{t("Recommendations")}</h2>
        <QueryState q={r} />
        <DataView value={r.data} />
      </section>
    </div>
  );
}
export async function download(path: string, name: string) {
  const b = await request<Blob>(path, { binary: true }),
    url = URL.createObjectURL(b),
    link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function History({ farm, report }: { farm: Farm; report: boolean }) {
  const { t, lang } = useLang(),
    [metric, set] = useState("ph"),
    q = useResource<Observation[]>(
      "/observations?" + query({ farm_id: farm.id, metric }),
    ),
    a = useAction(),
    m = metrics.find((v) => v[0] === metric)!,
    rows = (q.data || [])
      .filter(
        (o) =>
          o.data_mode === "live" &&
          o.quality_state !== "stale" &&
          o.value_num !== null,
      )
      .reverse()
      .map((o) => ({
        x: new Date(o.observed_at).toLocaleString(lang),
        value: o.value_num!,
      }));
  return (
    <section className="glass field-card">
      <h2>{t(report ? "Farm report" : "Measurement history")}</h2>
      <select
        aria-label={t("Measurement")}
        value={metric}
        onChange={(e) => set(e.target.value)}
      >
        {metrics.map(([k, v]) => (
          <option value={k} key={k}>
            {t(v)}
          </option>
        ))}
      </select>
      <QueryState q={q} />
      {rows.length ? (
        <Suspense>
          <Plot
            data={rows}
            series={[{ key: "value", label: t(m[1]) }]}
            unit={m[2]}
          />
        </Suspense>
      ) : (
        q.data && <Notice>{t("Not measured")}</Notice>
      )}
      <button
        className="quiet-button"
        disabled={a.busy}
        onClick={() =>
          void a.run(() =>
            download(
              "/farms/" + farm.id + "/datasets/export",
              "mahsul-observations.csv",
            ),
          )
        }
      >
        {t("Export observations")} â†“
      </button>
      {report && (
        <button onClick={() => window.print()}>{t("Print report")}</button>
      )}
      <p role="status">{t(a.message)}</p>
    </section>
  );
}
