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
const resource = [
  ["water_added", "Water added", "L"],
  ["water_recovered", "Water recovered", "L"],
  ["water_discharged", "Water discharged", "L"],
  ["nutrient_added", "Nutrients added", "g"],
] as const;
export default function Records({ farm }: { farm: Farm }) {
  const { t } = useLang(),
    cache = useQueryClient(),
    a = useAction(),
    [metric, setMetric] = useState("ph"),
    [cycle, setCycle] = useState(""),
    [job, setJob] = useState<Job | null>(null),
    [mapping, setMap] = useState<Record<string, string>>({}),
    [result, setResult] = useState<unknown>(null),
    cycles = useResource<Cycle[]>("/farms/" + farm.id + "/cycles"),
    imports = useResource<unknown[]>("/farms/" + farm.id + "/datasets"),
    all = [...metrics, ...resource],
    unit = all.find((v) => v[0] === metric)?.[2] || "",
    resourceEvent = resource.some((v) => v[0] === metric);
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
    const data = new FormData();
    data.set("farm_id", farm.id);
    if (cycle) data.set("cycle_id", cycle);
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
      <label className="field short">
        {t("Crop cycle")}
        <select value={cycle} onChange={(e) => setCycle(e.target.value)}>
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
          {job && (
            <>
              <h3>{t("Column mapping")}</h3>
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
                        "water_added",
                        "water_discharged",
                        "reservoir_volume_current",
                        "nutrients_added",
                        "plant_height",
                        "biomass",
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
                    await request("/imports/" + job.job_id + "/mapping", {
                      method: "PATCH",
                      data: {
                        column_mapping: Object.fromEntries(
                          Object.entries(mapping).filter(([, v]) => v),
                        ),
                      },
                    });
                    const saved = await request(
                      "/imports/" + job.job_id + "/confirm",
                      { method: "POST", data: {} },
                    );
                    setResult(saved);
                    setJob(null);
                    await cache.invalidateQueries({ queryKey: ["api"] });
                  })
                }
              >
                {t("Confirm import")}
              </button>
            </>
          )}
        </section>
      </div>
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
