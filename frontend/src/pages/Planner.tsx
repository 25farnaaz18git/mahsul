import { useState } from "react";
import { useFieldContext } from "../components/FieldContext";
import { useLang } from "../locales";
import { Notice } from "../components/FieldUI";
const inputs = [
  ["acres", "Land area", "ac"],
  ["usable", "Cultivated area", "ac"],
  ["budget", "Available budget", "¤"],
  ["fixed", "Shared infrastructure", "¤"],
  ["capacity", "Area per equipment unit", "ac"],
  ["equipment", "Equipment unit price", "¤"],
  ["labor", "Labor per cycle", "¤"],
  ["operating", "Other operating costs per cycle", "¤"],
  ["water", "Water per cultivated acre", "L/ac"],
  ["waterPrice", "Water price", "¤/L"],
  ["energy", "Energy per cultivated acre", "kWh/ac"],
  ["energyPrice", "Energy price", "¤/kWh"],
  ["yield", "Expected yield per acre", "kg/ac"],
  ["saleable", "Saleable share", "%"],
  ["price", "Selling price", "¤/kg"],
  ["down", "Downside yield change", "%"],
  ["up", "Best-case yield change", "%"],
] as const;
type Inputs = Record<string, string>;
export function calculate(v: Inputs) {
  if (
    inputs.some(
      ([k]) =>
        !v[k]?.trim() || !Number.isFinite(Number(v[k])) || Number(v[k]) < 0,
    )
  )
    return null;
  const n = (k: string) => Number(v[k]);
  if (
    n("usable") <= 0 ||
    n("usable") > n("acres") ||
    n("capacity") <= 0 ||
    n("saleable") > 100 ||
    n("down") > 100
  )
    return null;
  const area = n("usable"),
    units = Math.ceil(area / n("capacity")),
    capital = n("fixed") + units * n("equipment"),
    water = area * n("water"),
    power = area * n("energy"),
    running =
      n("labor") +
      n("operating") +
      water * n("waterPrice") +
      power * n("energyPrice"),
    cost = capital + running;
  return {
    capital,
    running,
    water,
    power,
    cost,
    units,
    gap: n("budget") - cost,
    scenarios: [1 - n("down") / 100, 1, 1 + n("up") / 100].map((factor) => {
      const yieldKg = n("yield") * area * factor,
        kg = (yieldKg * n("saleable")) / 100,
        revenue = kg * n("price"),
        net = revenue - cost;
      return {
        yieldKg,
        kg,
        revenue,
        net,
        roi: cost > 0 ? (100 * net) / cost : null,
        breakPrice: kg > 0 ? cost / kg : null,
        breakYield: n("price") > 0 ? cost / n("price") : null,
      };
    }),
  };
}
export default function Planner() {
  const { farm } = useFieldContext(),
    { lang, t } = useLang(),
    [v, set] = useState<Inputs>({}),
    [crop, setCrop] = useState(""),
    [method, setMethod] = useState(farm?.system_type || "hydroponics"),
    [location, setLocation] = useState(farm?.city || ""),
    [waterSource, setSource] = useState(""),
    [perAcre, per] = useState(false),
    [saved, save] = useState<{ crop: string; method: string; v: Inputs }[]>([]),
    r = calculate(v),
    currency = farm?.currency || "SAR",
    area = perAcre ? Number(v.usable) : 1;
  const fmt = (n: number | null) =>
      n == null
        ? "—"
        : new Intl.NumberFormat(lang, { maximumFractionDigits: 2 }).format(n),
    money = (n: number) => fmt(n / area) + " " + currency;
  return (
    <>
      <div className="field-title">
        <div>
          <small>
            <i />
            {t("Investment planning")}
          </small>
          <h1>{t("ROI planner")}</h1>
        </div>
      </div>
      <div className="planner-layout">
        <section className="field-card glass">
          <h2>{t("Your assumptions")}</h2>
          <p>
            {t(
              "Enter your own quotes and expected production for one crop cycle. All costs use the same currency.",
            )}
          </p>
          <div className="form-pair">
            {[
              ["Crop", crop, setCrop],
              ["Location", location, setLocation],
              ["Water source", waterSource, setSource],
            ].map(([label, value, fn]) => (
              <label className="field" key={String(label)}>
                {t(String(label))}
                <input
                  value={String(value)}
                  onChange={(e) => (fn as (v: string) => void)(e.target.value)}
                />
              </label>
            ))}
            <label className="field">
              {t("Cultivation method")}
              <select
                value={method}
                onChange={(e) => setMethod(e.target.value)}
              >
                <option value="hydroponics">{t("Hydroponics")}</option>
                <option value="aeroponics">{t("Aeroponics")}</option>
              </select>
            </label>
            {inputs.map(([k, label, u]) => (
              <label className="field" key={k}>
                {t(label)} <small>{u.replace("¤", currency)}</small>
                <input
                  type="number"
                  min={
                    ["usable", "acres", "capacity"].includes(k) ? 0.000001 : 0
                  }
                  step="any"
                  max={["saleable", "down"].includes(k) ? 100 : undefined}
                  value={v[k] || ""}
                  onChange={(e) => set({ ...v, [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
        </section>
        <div>
          <section className="field-card glass">
            <h2>{t("One-cycle cash forecast")}</h2>
            <p>
              {t(
                "Cash return deducts the full upfront investment and one cycle of operating costs. ROI divides this return by total cash outlay. Taxes, financing, resale and depreciation are excluded.",
              )}
            </p>
            <div className="segmented">
              {["Whole farm", "Per cultivated acre"].map((s, i) => (
                <button
                  aria-pressed={perAcre === !!i}
                  onClick={() => per(!!i)}
                  key={s}
                >
                  {t(s)}
                </button>
              ))}
            </div>
            {!r ? (
              <Notice>
                {t(
                  "Complete the assumptions. Cultivated area must fit within the land area.",
                )}
              </Notice>
            ) : (
              <>
                {[
                  ["Initial investment", money(r.capital)],
                  ["Operating expenses", money(r.running)],
                  ["Budget remaining", money(r.gap)],
                  ["Water requirement", fmt(r.water / area) + " L"],
                  ["Energy requirement", fmt(r.power / area) + " kWh"],
                ].map(([k, u]) => (
                  <div className="metric-row" key={k}>
                    {t(k)}
                    <b dir="ltr">{u}</b>
                  </div>
                ))}
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th />
                        {["Downside", "Expected", "Best case"].map((x) => (
                          <th key={x}>{t(x)}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {[
                        ["Expected yield", "yieldKg", "kg"],
                        ["Saleable yield", "kg", "kg"],
                        ["Revenue", "revenue", currency],
                        ["Net cash return", "net", currency],
                        ["ROI", "roi", "%"],
                        ["Break-even price", "breakPrice", currency + "/kg"],
                        ["Break-even saleable yield", "breakYield", "kg"],
                      ].map(([label, key, unit]) => (
                        <tr key={key}>
                          <th>{t(label)}</th>
                          {r.scenarios.map((s, i) => {
                            const n = s[key as keyof typeof s];
                            return (
                              <td key={i}>
                                <bdi>
                                  {fmt(
                                    n === null
                                      ? null
                                      : n /
                                          (["roi", "breakPrice"].includes(key)
                                            ? 1
                                            : area),
                                  )}{" "}
                                  {unit}
                                </bdi>
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <button
                  className="quiet-button"
                  disabled={!crop.trim()}
                  onClick={() =>
                    save([...saved, { crop, method, v: { ...v } }])
                  }
                >
                  {t("Keep for comparison")}
                </button>
              </>
            )}
          </section>
          <section className="glass field-card">
            <h2>{t("Trade-offs and risks")}</h2>
            <p>
              {t(
                method === "aeroponics"
                  ? "Mist delivery exposes roots to oxygen and requires regular nozzle inspection. Pump interruptions can stress exposed roots."
                  : "Recirculation can recover unused solution. Inspect pumps, channels and water chemistry to manage blockages and nutrient imbalance.",
              )}
            </p>
            <p>
              {t(
                "Saleable yield and market price affect cash recovery. Equipment cost increases when another unit is needed.",
              )}
            </p>
          </section>
        </div>
      </div>
      {saved.length > 0 && (
        <section className="field-card glass">
          <h2>{t("Crop comparisons")}</h2>
          {saved.map((s, i) => (
            <div className="metric-row" key={i}>
              <span>
                {s.crop} · {t(s.method)} · {s.v.usable} ac
              </span>
              <b>
                {t("Net cash return")} {fmt(calculate(s.v)!.scenarios[1].net)}{" "}
                {currency}
              </b>
              <button onClick={() => save(saved.filter((_, j) => j !== i))}>
                {t("Remove")}
              </button>
            </div>
          ))}
        </section>
      )}
    </>
  );
}
