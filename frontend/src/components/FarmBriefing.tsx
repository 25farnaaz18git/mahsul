import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Compass,
  Droplets,
  FlaskConical,
  Leaf,
  MapPin,
  ShieldAlert,
  Sprout,
  TrendingUp,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useLang } from "../locales";
import { request, useResource } from "../services/client";
import type { Analysis, Cycle, Observation } from "../services/models";

interface Action {
  id: string;
  action_code?: string;
  action_text: string;
  urgency: string;
  rationale?: string | null;
}

interface Intervention {
  id: string;
  action_code: string;
  applied_at: string;
  status: string;
  details?: { recommendation_id?: string };
}

const paramLabels: Record<string, string> = {
  water_temp: "Solution temperature",
  air_temp: "Air temperature",
  nutrients_added: "Nutrients added",
  water_discharged: "Water discharged",
  water_recovered: "Water recovered",
  water_added: "Water added",
  biomass: "Plant biomass",
  plant_height: "Plant height",
  humidity: "Humidity",
  ec: "Electrical conductivity",
  ph: "Solution pH",
  tds: "Dissolved solids",
  dli: "Daily light exposure",
  pump_status: "Pump operating status",
  mist_status: "Misting status",
  reservoir_volume_current: "Reservoir",
};

function targetRouteForAction(code?: string, text?: string): string {
  const s = ((code || "") + " " + (text || "")).toLowerCase();
  if (s.includes("water") || s.includes("reservoir") || s.includes("nutrient"))
    return "/optimizer";
  if (s.includes("yield") || s.includes("harvest") || s.includes("biomass"))
    return "/yield";
  if (s.includes("light") || s.includes("dli") || s.includes("stage"))
    return "/growthsense";
  return "/cropguard";
}

export default function FarmBriefing({
  farmId,
  actions,
  cycles,
  observations,
  analysis,
}: {
  farmId: string;
  actions: Action[] | undefined;
  cycles: Cycle[] | undefined;
  observations: Observation[] | undefined;
  analysis?: Analysis;
}) {
  const { t, lang } = useLang();
  const cache = useQueryClient();
  const [doneIds, setDoneIds] = useState<string[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);

  const interventions = useResource<Intervention[]>(
    "/interventions?farm_id=" + encodeURIComponent(farmId),
  );

  const completedCodes = new Set([
    ...doneIds,
    ...(interventions.data || []).map(
      (i) => i.details?.recommendation_id || i.action_code,
    ),
  ]);

  const rank = (s: string) =>
    ["urgent", "critical", "high"].includes(s)
      ? 0
      : ["normal", "medium"].includes(s)
        ? 1
        : s === "low"
          ? 2
          : 3;

  const groups = [
    { label: "Urgent", badge: "urgent" },
    { label: "Recommended today", badge: "today" },
    { label: "Monitor", badge: "monitor" },
    { label: "Routine maintenance", badge: "routine" },
  ] as const;

  async function markDone(a: Action) {
    setBusyId(a.id);
    try {
      await request("/interventions", {
        method: "POST",
        data: {
          farm_id: farmId,
          recommendation_id: a.id,
          action_code: a.action_code || "action_completed",
          status: "applied",
          details: { recommendation_id: a.id, action_text: a.action_text },
        },
      });
      setDoneIds((prev) => [...prev, a.id]);
      await cache.invalidateQueries({ queryKey: ["api"] });
    } finally {
      setBusyId(null);
    }
  }

  const activeCycles = cycles?.filter((c) => c.status === "active") || [];
  const recentObs =
    observations
      ?.filter(
        (o) =>
          o.data_mode === "live" &&
          o.quality_state !== "stale" &&
          o.value_num != null,
      )
      .slice(0, 6) || [];

  const engines = [
    {
      name: "GeoSense AI",
      path: "/geosense",
      icon: MapPin,
      desc: "Regional climate, water & dust risk",
      stat:
        (analysis?.regional_context as { city?: string } | undefined)?.city ||
        t("Saudi regions"),
    },
    {
      name: "GrowthSense AI",
      path: "/growthsense",
      icon: Sprout,
      desc: "Crop lifecycle & stage targets",
      stat: activeCycles[0]?.crop || t("Crop stages"),
    },
    {
      name: "CropGuard AI",
      path: "/cropguard",
      icon: ShieldAlert,
      desc: "Early warnings & anomaly timeline",
      stat:
        analysis?.health?.score != null
          ? analysis.health.score + "% " + t("Crop health")
          : t("Health check"),
    },
    {
      name: "YieldSense AI",
      path: "/yield",
      icon: TrendingUp,
      desc: "Biomass growth & harvest outlook",
      stat:
        analysis?.yield?.biomass_value != null
          ? analysis.yield.biomass_value +
            " " +
            (analysis.yield.biomass_unit || "g")
          : t("Harvest outlook"),
    },
    {
      name: "AquaOptimizer",
      path: "/optimizer",
      icon: Droplets,
      desc: "Reservoir balance & water plans",
      stat:
        analysis?.resources?.freshwater_in_l != null
          ? analysis.resources.freshwater_in_l + " L"
          : t("Water ledger"),
    },
    {
      name: "FarmLab",
      path: "/farmlab",
      icon: FlaskConical,
      desc: "What-if scenario simulator",
      stat: t("Scenario workbench"),
    },
  ];

  return (
    <div className="briefing-stack">
      {/* Smart Daily Action Planner */}
      <section className="glass field-card intelligence-brief">
        <header className="brief-header">
          <div>
            <small>
              <Compass size={14} /> {t("Farm intelligence")}
            </small>
            <h2>{t("Daily action planner")}</h2>
          </div>
          <Link className="quiet-button" to="/copilot">
            {t("Ask AgriCopilot")} ↗
          </Link>
        </header>

        {actions?.length ? (
          <div className="planner-groups">
            {groups.map((g, i) => {
              const items = actions.filter((v) => rank(v.urgency) === i);
              if (!items.length) return null;
              return (
                <section key={g.label} className="planner-group">
                  <h3>
                    <span className={"urgency-dot " + g.badge} />
                    {t(g.label)}
                  </h3>
                  {items.map((a) => {
                    const isDone =
                      completedCodes.has(a.id) ||
                      (a.action_code ? completedCodes.has(a.action_code) : false);
                    return (
                      <details key={a.id} className={isDone ? "is-done" : ""}>
                        <summary>
                          <span>{a.action_text}</span>
                          {isDone && (
                            <em className="done-pill">
                              <CheckCircle2 size={13} /> {t("Completed")}
                            </em>
                          )}
                        </summary>
                        <div className="planner-detail">
                          <p>
                            {a.rationale ||
                              t("Based on your latest confirmed farm measurements and crop requirements.")}
                          </p>
                          <div className="planner-actions">
                            <Link
                              className="quiet-button"
                              to={targetRouteForAction(a.action_code, a.action_text)}
                            >
                              {t("Open engine")} ↗
                            </Link>
                            {!isDone && (
                              <button
                                type="button"
                                className="forest-button"
                                disabled={busyId === a.id}
                                onClick={() => void markDone(a)}
                              >
                                <CheckCircle2 size={14} />
                                {busyId === a.id ? t("Saving…") : t("Mark done")}
                              </button>
                            )}
                          </div>
                        </div>
                      </details>
                    );
                  })}
                </section>
              );
            })}
          </div>
        ) : (
          <p className="muted-note">
            {t(
              actions
                ? "No urgent actions right now. Keep logging daily measurements to stay ahead of stress."
                : "Loading…",
            )}
          </p>
        )}
      </section>

      {/* Crop Growth Progress & Recent Observations */}
      <div className="field-columns">
        <section className="glass field-card">
          <h2>
            <Sprout size={18} />
            {t("Crop growth progress")}
          </h2>
          {activeCycles.length ? (
            <div className="cycle-progress-list">
              {activeCycles.map((c) => {
                const ext = c as Cycle & {
                  transplant_at?: string;
                  expected_harvest_at?: string;
                };
                const startIso = ext.transplant_at || c.planted_at;
                const daysElapsed = startIso
                  ? Math.max(0, Math.floor((Date.now() - Date.parse(startIso)) / 86400000))
                  : null;
                const targetDays =
                  c.crop.toLowerCase() === "tomato"
                    ? 90
                    : c.crop.toLowerCase() === "basil"
                      ? 45
                      : 35;
                const pct =
                  daysElapsed != null
                    ? Math.min(100, Math.round((daysElapsed / targetDays) * 100))
                    : 0;
                return (
                  <div className="cycle-progress-item" key={c.id}>
                    <div className="metric-row">
                      <b>
                        {c.crop} {c.cultivar ? `(${c.cultivar})` : ""}
                      </b>
                      <span>{c.user_confirmed_stage || t("Stage unreported")}</span>
                    </div>
                    <div className="progress-track" aria-hidden="true">
                      <div style={{ width: pct + "%" }} />
                    </div>
                    <div className="metric-row">
                      <small>
                        {daysElapsed != null
                          ? `${daysElapsed} ${t("days elapsed")}`
                          : t("Planting date unavailable")}
                      </small>
                      <small>
                        {ext.expected_harvest_at
                          ? `${t("Expected harvest")}: ${new Date(ext.expected_harvest_at).toLocaleDateString(lang)}`
                          : t("Harvest date unavailable")}
                      </small>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="muted-note">{t("No active crop cycles registered.")}</p>
          )}
        </section>

        <section className="glass field-card">
          <h2>
            <Leaf size={18} />
            {t("Recent observations")}
          </h2>
          {recentObs.length ? (
            recentObs.map((o) => (
              <div className="metric-row" key={o.id}>
                <span>
                  {t(paramLabels[o.parameter] || o.parameter.replaceAll("_", " "))}
                </span>
                <b dir="ltr">
                  {o.value_num} {o.unit || ""}
                </b>
                <small>{new Date(o.observed_at).toLocaleDateString(lang)}</small>
              </div>
            ))
          ) : (
            <p className="muted-note">{t("No recent measurements recorded.")}</p>
          )}
          <div style={{ marginTop: "12px" }}>
            <Link className="quiet-button" to="/datasets">
              {t("Enter a measurement")} ↗
            </Link>
          </div>
        </section>
      </div>

      {/* 6 AI Engine Intelligence Hub */}
      <section className="glass field-card">
        <header className="brief-header">
          <div>
            <small>{t("Analytical engines")}</small>
            <h2>{t("Explore farm intelligence")}</h2>
          </div>
        </header>
        <div className="engine-hub-grid">
          {engines.map((eng) => {
            const Icon = eng.icon;
            return (
              <Link key={eng.path} to={eng.path} className="engine-hub-card">
                <div className="engine-hub-icon">
                  <Icon size={18} />
                </div>
                <div>
                  <strong>{eng.name}</strong>
                  <p>{t(eng.desc)}</p>
                  <small>{eng.stat}</small>
                </div>
              </Link>
            );
          })}
        </div>
      </section>
    </div>
  );
}
