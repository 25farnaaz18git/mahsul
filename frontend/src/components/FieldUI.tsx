import { useRef, useState, type ReactNode } from "react";
import { RefreshCw, Leaf } from "lucide-react";
import { Link } from "react-router-dom";
import { useLang } from "../locales";
import { errorText } from "../services/client";
export function Notice({
  children,
  retry,
}: {
  children: ReactNode;
  retry?: () => void;
}) {
  const { t } = useLang();
  return (
    <div className="field-notice" role="status">
      <Leaf size={18} />
      <div>{children}</div>
      {retry && (
        <button onClick={retry}>
          <RefreshCw size={14} /> {t("Retry")}
        </button>
      )}
    </div>
  );
}
export function QueryState({
  q,
}: {
  q: {
    isLoading: boolean;
    isError: boolean;
    error: unknown;
    refetch: () => unknown;
  };
}) {
  const { t } = useLang();
  if (q.isLoading) return <Notice>{t("Loading…")}</Notice>;
  if (q.isError)
    return <Notice retry={() => q.refetch()}>{t(errorText(q.error))}</Notice>;
  return null;
}
export function NoFarm() {
  const { t } = useLang();
  return (
    <div className="farm-empty glass">
      <i className="empty-leaf">
        <Leaf />
      </i>
      <h2>{t("Register your first farm")}</h2>
      <p>
        {t(
          "Add your cultivation method and crop cycle to start a farm record.",
        )}
      </p>
      <Link data-guide="overview" className="forest-button" to="/farms">
        {t("Add farm")} ↗
      </Link>
    </div>
  );
}
export function useAction() {
  const [busy, setBusy] = useState(false),
    lock = useRef(false),
    [message, setMessage] = useState("");
  async function run(fn: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setMessage("");
    try {
      await fn();
    } catch (e) {
      setMessage(errorText(e));
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  return { busy, message, setMessage, run };
}
export function Field({
  name,
  label,
  type = "text",
  unit,
  required = true,
  value,
}: {
  name: string;
  label: string;
  type?: string;
  unit?: string;
  required?: boolean;
  value?: string | number;
}) {
  const { t } = useLang();
  return (
    <label className="field">
      {t(label)}
      {unit && " · " + unit}
      <input
        name={name}
        type={type}
        required={required}
        step={type === "number" ? "any" : undefined}
        defaultValue={value}
      />
    </label>
  );
}
export function DataView({ value }: { value: unknown }) {
  const { t } = useLang();
  if (value == null) return <span>{t("Insufficient data")}</span>;
  if (Array.isArray(value))
    return value.length ? (
      <div className="result-list">
        {value.slice(0, 25).map((v, i) => (
          <div key={i}>
            <DataView value={v} />
          </div>
        ))}
        {value.length > 25 && (
          <small>
            {t("Showing")} 25 / {value.length}
          </small>
        )}
      </div>
    ) : (
      <span>{t("No records")}</span>
    );
  if (typeof value === "object")
    return (
      <dl className="result-fields">
        {Object.entries(value)
          .filter(
            ([k]) =>
              !["id", "farm_id", "cycle_id", "owner_id", "request_id"].includes(
                k,
              ),
          )
          .map(([k, v]) => (
            <div key={k}>
              <dt>{t(k.replaceAll("_", " "))}</dt>
              <dd>
                <DataView value={v} />
              </dd>
            </div>
          ))}
      </dl>
    );
  if (typeof value === "string" && /^https?:\/\/[^\s]+$/.test(value)) return <a href={value} target="_blank" rel="noreferrer" dir="ltr">{new URL(value).hostname} ↗</a>;
  return <span dir="auto">{t(String(value))}</span>;
}
