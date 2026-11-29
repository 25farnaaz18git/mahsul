import i18n from "i18next";
import { initReactI18next, useTranslation } from "react-i18next";
import catalog from "./catalog.json";
export type Lang = "en" | "hi" | "ar";
export const languages = { en: "English", hi: "हिन्दी", ar: "العربية" };
export const localLanguage = (): Lang => {
  try {
    const l = localStorage.getItem("mahsul.language");
    return l === "ar" || l === "hi" ? l : "en";
  } catch {
    return "en";
  }
};
const resources = Object.fromEntries(
  (["en", "hi", "ar"] as const).map((l, i) => [
    l,
    {
      translation: Object.fromEntries(
        Object.entries(catalog).map(([key, v]) => [
          key,
          i === 0 ? key : v[i - 1],
        ]),
      ),
    },
  ]),
);
void i18n
  .use(initReactI18next)
  .init({
    resources,
    lng: localLanguage(),
    fallbackLng: "en",
    keySeparator: false,
    nsSeparator: false,
    interpolation: { escapeValue: false },
    initImmediate: false,
  });
function apply(l: string) {
  document.documentElement.lang = l;
  document.documentElement.dir = l === "ar" ? "rtl" : "ltr";
}
apply(i18n.language);
i18n.on("languageChanged", (l) => {
  apply(l);
  try {
    localStorage.setItem("mahsul.language", l);
  } catch {}
});
export function useLang() {
  const { t, i18n: i } = useTranslation();
  return {
    t: (key: string) => String(t(key)),
    lang: i.language as Lang,
    setLang: (l: Lang) => i.changeLanguage(l),
  };
}
export default i18n;
