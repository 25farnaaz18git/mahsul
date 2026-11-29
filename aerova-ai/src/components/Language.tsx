import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Globe2 } from "lucide-react";
import { languages, useLang, type Lang } from "../locales";
export default function Language() {
  const { lang, setLang, t } = useLang(),
    [open, show] = useState(false),
    root = useRef<HTMLDivElement>(null),
    trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    function dismiss(e: PointerEvent) {
      if (!root.current?.contains(e.target as Node)) show(false);
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);
  return (
    <div
      className="lang-picker"
      ref={root}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          show(false);
          trigger.current?.focus();
        }
      }}
    >
      <button
        ref={trigger}
        aria-label={t("Language")}
        aria-expanded={open}
        onClick={() => show(!open)}
      >
        <Globe2 size={16} />
        {lang.toUpperCase()}
        <ChevronDown size={12} />
      </button>
      {open && (
        <div className="lang-options">
          {Object.entries(languages).map(([k, label]) => (
            <button
              lang={k}
              key={k}
              onClick={() => {
                void setLang(k as Lang);
                show(false);
                trigger.current?.focus();
              }}
            >
              {label}
              {k === lang && <Check size={15} />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
