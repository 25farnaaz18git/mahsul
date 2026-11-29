import { useLang } from "../locales";
import { useState } from "react";
const path = [
  ["Sensor", "EC probe Â· 2.31 mS/cm"],
  ["Process", "Align timestamps and inspect calibration."],
  ["Model", "Illustrative anomaly detector input."],
  ["Predict", "Flag the rising conductivity trace."],
  ["Explain", "Recent EC drift contributes to the example score."],
  ["Review", "Check the probe and refill record."],
];
export function InferencePath() {
  const { t } = useLang();
  const [selected, setSelected] = useState(0);
  return (
    <div className="inference-path">
      <div
        className="pipeline-nodes"
        role="group"
        aria-label={t("Inspect the prediction pipeline")}
      >
        {path.map(([label], i) => (
          <button
            key={t(label)}
            onClick={() => setSelected(i)}
            aria-pressed={i === selected}
          >
            <i />
            {t(label)}
          </button>
        ))}
      </div>
      <p aria-live="polite">{t(path[selected][1])}</p>
    </div>
  );
}
