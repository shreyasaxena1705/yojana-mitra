import { TRANSLATIONS, type Lang } from "@/i18n";

export function cx(...parts: (string | false | null | undefined)[]) {
  return parts.filter(Boolean).join(" ");
}

/** Dates are stored in UTC and shown in the user's local format (spec §4). */
export function formatDate(iso: string | null | undefined, withTime = false, lang: Lang = "en") {
  if (!iso) return "—";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString(lang === "hi" ? "hi-IN" : "en-IN", withTime
    ? { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "numeric", month: "short", year: "numeric" });
}

export function bytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export const fieldLabel = (f: string, lang: Lang = "en") =>
  TRANSLATIONS[lang].fields[f] ?? f.replace(/_/g, " ");

export function sentenceCase(code: string) {
  const s = code.replace(/_/g, " ").toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
}
