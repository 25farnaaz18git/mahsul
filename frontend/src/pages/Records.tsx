import {useLocation} from "react-router-dom";
import {csvRows} from "../services/cycleHistory";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useLang } from "../locales";
import {
  Field,
  DataView,
  QueryState,
  Notice,
  useAction,
} from "../components/FieldUI";
import { useResource, request } from "../services/client";
import { metrics, type Farm, type Cycle } from "../services/models";
import { download } from "./FieldTools";
type Job = {
  job_id: string;
  status: string;
  row_count?: number;
  column_mapping?: Record<string, string>;
  validation_summary?: { columns: string[]; sample_rows: unknown[] };
};
type MeterReading = {
  value: string;
  unit: string | null;
  meter_type: string;
  confidence: string;
  readable: boolean;
};
type MediaAnalysis =
  | {
      kind: "meter";
      readings?: MeterReading[];
      image_quality?: string;
      limitations?: string[];
    }
  | {
      kind: "crop";
      visible_observations?: string[];
      possible_stress_indicators?: string[];
      hypotheses?: unknown[];
      growth_stage_estimate?: string;
      limitations?: string[];
      recommended_measurements?: string[];
    };
const resource = [
  ["water_added", "Water added", "L"],
  ["water_recovered", "Water recovered", "L"],
  ["water_discharged", "Water discharged", "L"],
  ["nutrient_added", "Nutrients added", "g"],
] as const;
export default function Records({ farm }: { farm: Farm }) {
  const origin=useLocation().state;
  const { t } = useLang(),
    cache = useQueryClient(),
    a = useAction(),
    [metric, setMetric] = useState("ph"),
    [cycle, setCycle] = useState<string>(origin?.cycle||""),
    [job, setJob] = useState<Job | null>(null),
    [mapping, setMap] = useState<Record<string, string>>({}),
    [result, setResult] = useState<unknown>(null),
    [csv,setCsv]=useState<string[][]>([]), [receipt,setReceipt]=useState<{source:number;measurements:number;errors:number;recognized:string[];ignored:string[];dates:string[];duplicates:number;coverage:number;crop:string}>(),
    [photoKind, setPhotoKind] = useState<"crop" | "meter">("crop"),
    [photoAnalysis, setPhotoAnalysis] = useState<MediaAnalysis | null>(null),
    cycles = useResource<Cycle[]>("/farms/" + farm.id + "/cycles"),
    imports = useResource<unknown[]>("/farms/" + farm.id + "/datasets"),
    all = [...metrics, ...resource],
    unit = all.find((v) => v[0] === metric)?.[2] || "",
    resourceEvent = resource.some((v) => v[0] === metric);
  async function analyzePhoto(file: File) {
    if (file.size > 10 * 1024 * 1024) {
      a.setMessage("File exceeds the 10 MB limit.");
      return;
    }
    const form = new FormData();
    form.set("farm_id", farm.id);
    form.set("kind", photoKind === "meter" ? "meter_photo" : "crop_photo");
    form.set("file", file);
    const uploaded = await request<{ media_id: string }>("/media/upload", {
      method: "POST",
      data: form,
    });
    const analyzed = await request<Omit<MediaAnalysis, "kind">>("/media/analyze", {
      method: "POST",
      data: { media_id: uploaded.media_id, kind: photoKind },
    });
    const full = { ...analyzed, kind: photoKind } as MediaAnalysis;
    setPhotoAnalysis(full);
    const hasContent =
      full.kind === "crop"
        ? !!full.visible_observations?.length
        : !!full.readings?.length;
    if (hasContent) {
      if (full.kind === "crop") {
        try {
          localStorage.setItem(
            "mahsul:lastCropPhoto:" + farm.id,
            JSON.stringify({
              at: new Date().toISOString(),
              cycleId: cycle || null,
              growth_stage_estimate: full.growth_stage_estimate,
              visible_observations: full.visible_observations || [],
              possible_stress_indicators: full.possible_stress_indicators || [],
            }),
          );
        } catch {
          // ignore storage quota errors
        }
      }
      await cache.invalidateQueries({ queryKey: ["api"] });
      a.setMessage("Analysis complete. Review results below.");
    }
  }
  async function saveMeterReadings(readings: MeterReading[]) {
    const mapParam: Record<string, [string, string]> = {
      ph: ["ph", "pH"],
      ec: ["ec", "mS/cm"],
      temperature: ["water_temp", "°C"],
      water_temp: ["water_temp", "°C"],
      air_temp: ["air_temp", "°C"],
      humidity: ["humidity", "%"],
    };
    const observations = readings
      .filter((r) => r.readable && Number.isFinite(Number(r.value)))
      .map((r) => {
        const [parameter, defaultUnit] = mapParam[r.meter_type] || [r.meter_type, r.unit || ""];
        return {
          parameter,
          unit: r.unit || defaultUnit,
          value_num: Number(r.value),
          observed_at: new Date().toISOString(),
          source_type: "reported",
        };
      });
    if (!observations.length) {
      a.setMessage("No readable numeric measurements to save.");
      return;
    }
    const saved = await request<{ created: number; validation_errors: unknown[] }>(
      "/observations",
      {
        method: "POST",
        data: { farm_id: farm.id, cycle_id: cycle || undefined, observations },
      },
    );
    if (saved.validation_errors?.length) {
      setResult(saved.validation_errors);
      a.setMessage("Check the submitted values.");
    } else {
      setPhotoAnalysis(null);
      await request("/analytics/run", {
        method: "POST",
        data: { farm_id: farm.id, cycle_id: cycle || undefined },
      }).catch(() => {});
      if (cycle) {
        await request("/analytics/run", {
          method: "POST",
          data: { farm_id: farm.id },
        }).catch(() => {});
      }
      a.setMessage("Saved");
      await cache.invalidateQueries({ queryKey: ["api"] });
    }
  }
  async function upload(file: File) {
    if (file.size > 10 * 1024 * 1024) {
      a.setMessage("File exceeds the 10 MB limit.");
      return;
    }
    let csv = file;
    if (/\.xlsx$/i.test(file.name)) {
      const { default: read } = await import("read-excel-file");
      const rows = await read(file);
      if (rows.length > 50000) {
        a.setMessage("File is too large.");
        return;
      }
      const cell = (v: unknown) =>
        '"' +
        (v instanceof Date ? v.toISOString() : String(v ?? "")).replaceAll(
          '"',
          '""',
        ) +
        '"';
      csv = new File(
        [rows.map((row) => row.map(cell).join(",")).join("\r\n")],
        file.name.replace(/\.xlsx$/i, ".csv"),
        { type: "text/csv" },
      );
    }
    let targetCycle = cycle;
    if (!targetCycle && cycles.data?.length) {
      const lower = file.name.toLowerCase();
      const matched =
        cycles.data.find((c) => lower.includes(c.crop.toLowerCase())) ||
        (cycles.data.length === 1 ? cycles.data[0] : undefined);
      if (matched) {
        targetCycle = matched.id;
        setCycle(matched.id);
      }
    }
    if (!targetCycle) {
      a.setMessage("Select a crop cycle before importing.");
      return;
    }
    const parsed=csvRows((await csv.text()).replace(/^\uFEFF/,""));
    setCsv(parsed);
    const data = new FormData();
    data.set("farm_id", farm.id);
    if (targetCycle) data.set("cycle_id", targetCycle);
    data.set("file", csv);
    const j = await request<Job>("/imports/csv", { method: "POST", data });
    if (j.status === "duplicate") {
      setJob(null);
      a.setMessage("This file was already imported.");
      return;
    }
    const preview = await request<Job>("/imports/" + j.job_id + "/preview");
    setJob(preview);
    setMap(preview.column_mapping || {});
    setResult(null);
  }
  return (
    <>
      {receipt&&<section className="glass field-card"><h2>{t("Import summary")}</h2><p>{farm.name} · {receipt.crop} · {receipt.dates.map(d=>new Date(d).toLocaleDateString(document.documentElement.lang)).join(" – ")}</p><div className="range-matrix">{[["Source rows",receipt.source],["Saved measurements",receipt.measurements],["Rejected cells",receipt.errors],["Repeated source rows",receipt.duplicates],["Measurement completeness",receipt.coverage.toFixed(1)+"%"]].map(([k,v])=><div key={k}><small>{t(String(k))}</small><b>{v}</b></div>)}</div><p>{t("Recognized columns")} · {receipt.recognized.join(", ")}</p><p>{t("Skipped columns")} · {receipt.ignored.join(", ")||"—"}</p></section>}
      <label className="field short">
        {t("Crop cycle")}
        <select disabled={!!job||a.busy} value={cycle} onChange={(e) => setCycle(e.target.value)}>
          <option value="">{t("Whole farm")}</option>
          {cycles.data?.map((v) => (
            <option key={v.id} value={v.id}>
              {v.crop} · {v.planted_at?.slice(0, 10)}
            </option>
          ))}
        </select>
      </label>
      <QueryState q={cycles} />
      <div className="field-columns">
        <section className="glass field-card">
          <h2>{t("Enter a measurement")}</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = e.currentTarget,
                d = new FormData(f);
              void a.run(async () => {
                const timestamp = new Date(String(d.get("time"))).toISOString(),
                  n = Number(d.get("value")),
                  data = resourceEvent
                    ? {
                        resource_events: [
                          {
                            event_type: metric,
                            occurred_at: timestamp,
                            [metric === "nutrient_added"
                              ? "mass_g"
                              : "volume_l"]: n,
                          },
                        ],
                      }
                    : {
                        observations: [
                          {
                            parameter: metric,
                            unit,
                            value_num: n,
                            observed_at: timestamp,
                            source_type: "reported",
                          },
                        ],
                      };
                const r = await request<{
                  created: number;
                  validation_errors: unknown[];
                }>("/observations", {
                  method: "POST",
                  data: {
                    farm_id: farm.id,
                    cycle_id: cycle || undefined,
                    ...data,
                  },
                });
                if (r.validation_errors?.length) {
                  setResult(r.validation_errors);
                  a.setMessage("Check the submitted values.");
                } else {
                  f.reset();
                  setResult(null);
                  await request("/analytics/run", {
                    method: "POST",
                    data: { farm_id: farm.id, cycle_id: cycle || undefined },
                  }).catch(() => {});
                  if (cycle) {
                    await request("/analytics/run", {
                      method: "POST",
                      data: { farm_id: farm.id },
                    }).catch(() => {});
                  }
                  a.setMessage("Saved");
                  await cache.invalidateQueries({ queryKey: ["api"] });
                }
              });
            }}
          >
            <label className="field">
              {t("Measurement")}
              <select
                value={metric}
                onChange={(e) => setMetric(e.target.value)}
              >
                {all.map(([k, v]) => (
                  <option key={k} value={k}>
                    {t(v)}
                  </option>
                ))}
              </select>
            </label>
            <Field name="value" type="number" label="Value" unit={unit} />
            <Field name="time" label="Observation time" type="datetime-local" />
            <button className="forest-button" disabled={a.busy}>
              {t("Save measurement")}
            </button>
          </form>
        </section>
        <section className="glass field-card">
          <h2>{t("Import observations")}</h2>
          <p>
            {t(
              "Upload a CSV or Excel workbook. Review the mapping before confirming the import.",
            )}
          </p>
          <button
            className="quiet-button"
            disabled={a.busy}
            onClick={() =>
              void a.run(() =>
                download("/imports/template", "mahsul-template.csv"),
              )
            }
          >
            {t("Download CSV template")}
          </button>
          <input
            aria-label={t("Upload file")}
            type="file"
            accept=".csv,.xlsx"
            disabled={a.busy}
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) void a.run(() => upload(file));
            }}
          />
          {a.message && <Notice>{t(a.message)}</Notice>}
          {job && (
            <>
              <h3>{t("Column mapping")}</h3><p>{farm.name} · {cycles.data?.find(c=>c.id===cycle)?.crop}</p><p>{t("Skipped columns")}: {job.validation_summary?.columns.filter(k=>!mapping[k]).join(", ")||"—"}</p><button type="button" onClick={()=>setJob(null)}>{t("Cancel")}</button>
              {job.validation_summary?.columns.map((c) => (
                <label className="field" key={c}>
                  {c}
                  <select
                    value={mapping[c] || ""}
                    onChange={(e) =>
                      setMap({ ...mapping, [c]: e.target.value })
                    }
                  >
                    {[
                      "",
                      "observed_at",
                      ...new Set([
                        ...metrics.map((v) => v[0]),
                        "tds",
                        "dli",
                        "pump_status",
                        "mist_status",
                        "water_added",
                        "water_discharged",
                        "water_recovered",
                        "reservoir_volume_current",
                        "nutrients_added",
                        "plant_height",
                        "biomass",
                        "dissolved_oxygen",
                        "n",
                        "p",
                        "k",
                        "ca",
                        "mg",
                        "s",
                        "longest_leaf_mm",
                        "widest_leaf_mm",
                        "head_width_mm",
                        "leaf_number",
                        ...Object.values(job.column_mapping || {}),
                      ]),
                    ].map((k) => (
                      <option key={k} value={k}>
                        {k ? t(k) : t("Skip column")}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
              <details>
                <summary>{t("Preview rows")}</summary>
                <DataView value={job.validation_summary?.sample_rows} />
              </details>
              <button
                className="forest-button"
                disabled={
                  a.busy || !Object.values(mapping).filter(Boolean).length
                }
                onClick={() =>
                  void a.run(async () => {
                    const header=csv[0]||[], source=csv.slice(1), dateColumn=header.findIndex(k=>mapping[k]==="observed_at"),measureCols=header.filter(k=>mapping[k]&&mapping[k]!=="observed_at"), dates=source.map(r=>r[dateColumn]);
                    if(!source.length||dateColumn<0||dates.some(d=>!d?.trim()||!Number.isFinite(Date.parse(d)))){a.setMessage("Map a valid timestamp for every row before importing.");return}
                    const sorted=dates.map(d=>new Date(d).toISOString()).sort();
                    await request("/imports/" + job.job_id + "/mapping", {
                      method: "PATCH",
                      data: {
                        column_mapping: Object.fromEntries(
                          Object.entries(mapping).filter(([, v]) => v),
                        ),
                      },
                    });
                    const saved = await request<{imported_rows:number;error_rows:number}>(
                      "/imports/" + job.job_id + "/confirm",
                      { method: "POST", data: {} },
                    );
                    setReceipt({source:source.length,measurements:saved.imported_rows,errors:saved.error_rows,recognized:Object.keys(mapping).filter(k=>mapping[k]),ignored:header.filter(k=>!mapping[k]),dates:[sorted[0],sorted[sorted.length-1]],duplicates:source.length-new Set(source.map(r=>JSON.stringify(r))).size,coverage:measureCols.length?100*source.reduce((sum,r)=>sum+measureCols.filter(k=>r[header.indexOf(k)]?.trim()).length,0)/(source.length*measureCols.length):0,crop:cycles.data?.find(c=>c.id===cycle)?.crop||""});
                    setJob(null);setResult(null);
                    await request("/analytics/run",{method:"POST",data:{farm_id:farm.id,cycle_id:cycle}}).catch(()=>{});
                    await request("/analytics/run",{method:"POST",data:{farm_id:farm.id}}).catch(()=>{});
                    await cache.invalidateQueries({ queryKey: ["api"] });
                    await cache.refetchQueries({ queryKey: ["api"] });
                    a.setMessage("Import confirmed and farm analytics updated.");
                  })
                }
              >
                {t("Confirm import")}
              </button>
            </>
          )}
        </section>
      </div>
      <section className="glass field-card">
        <h2>{t("Crop & meter photograph analysis")}</h2>
        <p>
          {t(
            "Upload a crop or meter photograph (JPEG, PNG, WebP). Review extracted readings before saving. Leaf photographs alone cannot determine exact pH, EC or nutrient concentrations.",
          )}
        </p>
        <div className="form-pair">
          <label className="field">
            {t("Photograph type")}
            <select
              value={photoKind}
              onChange={(e) => {
                setPhotoKind(e.target.value as "crop" | "meter");
                setPhotoAnalysis(null);
              }}
            >
              <option value="crop">{t("Crop photograph")}</option>
              <option value="meter">{t("Meter photograph")}</option>
            </select>
          </label>
          <label className="field">
            {t("Upload photograph")}
            <input
              aria-label={t("Upload photograph")}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              disabled={a.busy}
              onChange={(e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (file) void a.run(() => analyzePhoto(file));
              }}
            />
          </label>
        </div>
        {photoAnalysis && (() => {
          // Pull out the error/limitations to show friendly notice
          const anyError = (photoAnalysis as Record<string, unknown>)["error"] as string | undefined;
          const limitations: string[] = (
            (photoAnalysis as Record<string, unknown>)["limitations"] as string[] | undefined
          ) ?? [];

          if (anyError || (limitations.length > 0 && photoAnalysis.kind === "crop" &&
              !(photoAnalysis as {visible_observations?: unknown[]}).visible_observations?.length &&
              !(photoAnalysis as {possible_stress_indicators?: unknown[]}).possible_stress_indicators?.length)) {
            return (
              <Notice>
                {limitations[0] ?? anyError ?? t("Analysis temporarily unavailable. Try again or enter readings manually.")}
              </Notice>
            );
          }

          // Safe-filter: strip internal `error` key from DataView output
          const displayData = Object.fromEntries(
            Object.entries(photoAnalysis as Record<string, unknown>).filter(([k]) => k !== "error" && k !== "kind")
          );

          return (
            <div>
              <DataView value={displayData} />
              {photoAnalysis.kind === "meter" &&
                !!photoAnalysis.readings?.some((r) => r.readable) && (
                  <button
                    className="forest-button"
                    disabled={a.busy}
                    onClick={() =>
                      void a.run(() => saveMeterReadings(photoAnalysis.readings || []))
                    }
                  >
                    {t("Save verified readings")}
                  </button>
                )}
            </div>
          );
        })()}
      </section>
      {a.message && <Notice>{t(a.message)}</Notice>}
      {result != null && (
        <section className="glass field-card">
          <DataView value={result} />
        </section>
      )}
      <details className="glass field-card">
        <summary>{t("Import history")}</summary>
        <QueryState q={imports} />
        <DataView value={imports.data} />
      </details>
    </>
  );
}
