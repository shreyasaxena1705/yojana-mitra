import { en, type Messages } from "./en";
import { hi } from "./hi";

export type Lang = "en" | "hi";
export type { Messages };

export const TRANSLATIONS: Record<Lang, Messages> = { en, hi };

export function fmt(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? String(vars[k]) : `{${k}}`));
}
