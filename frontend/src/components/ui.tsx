// Shared UI primitives. Every page builds from these so the product stays consistent.
import { forwardRef, useId, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode,
  type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { Link, type LinkProps } from "react-router-dom";

import { useLanguage } from "@/app/providers";
import { fmt } from "@/i18n";
import type { AssessmentStatus, Outcome } from "@/types/api";
import { cx } from "@/utils/format";

/* ---------- Buttons ---------- */
type Variant = "primary" | "secondary" | "ghost" | "danger";
const variants: Record<Variant, string> = {
  primary: "bg-ink text-white hover:bg-ink-soft disabled:bg-ink/50",
  secondary: "bg-surface text-ink border border-line hover:border-ink/40 disabled:opacity-60",
  ghost: "text-ink hover:bg-ink/5 disabled:opacity-50",
  danger: "bg-danger text-white hover:bg-danger/90 disabled:opacity-60",
};
const sizes = { sm: "min-h-8 px-3 py-1 text-sm", md: "min-h-10 px-4 py-2", lg: "min-h-12 px-6 py-2.5 text-lg" };

interface BtnProps extends ButtonHTMLAttributes<HTMLButtonElement> { variant?: Variant; size?: keyof typeof sizes; loading?: boolean }
export function Button({ variant = "primary", size = "md", loading, className, children, disabled, ...rest }: BtnProps) {
  return (
    <button {...rest} disabled={disabled || loading} aria-busy={loading || undefined}
      className={cx("inline-flex items-center justify-center gap-2 rounded-control font-semibold transition-colors disabled:cursor-not-allowed",
        variants[variant], sizes[size], className)}>
      {loading && <Spinner small />}
      {children}
    </button>
  );
}

export function LinkButton({ variant = "primary", size = "md", className, ...rest }: LinkProps & { variant?: Variant; size?: keyof typeof sizes }) {
  return <Link {...rest} className={cx("inline-flex items-center justify-center gap-2 rounded-control font-semibold transition-colors",
    variants[variant], sizes[size], className)} />;
}

/* ---------- Form fields ---------- */
interface FieldShell { label: string; hint?: ReactNode; error?: string; required?: boolean }
function Shell({ id, label, hint, error, required, children }: FieldShell & { id: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold text-text">
        {label}{required && <span className="text-danger" aria-hidden> *</span>}
      </label>
      {children}
      {hint && !error && <p id={`${id}-hint`} className="text-sm text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} className="text-sm font-medium text-danger">{error}</p>}
    </div>
  );
}
const control = "w-full rounded-control border bg-surface px-3 text-text placeholder:text-muted/70 focus:border-ink focus:outline-none focus:ring-2 focus:ring-accent/40";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & FieldShell>(
  function Input({ label, hint, error, required, className, ...rest }, ref) {
    const id = useId();
    return (
      <Shell id={id} label={label} hint={hint} error={error} required={required}>
        <input ref={ref} id={id} required={required} aria-invalid={!!error || undefined}
          aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
          className={cx(control, "h-11", error ? "border-danger" : "border-line", className)} {...rest} />
      </Shell>
    );
  });

export function Select({ label, hint, error, required, options, placeholder, className, ...rest }:
  SelectHTMLAttributes<HTMLSelectElement> & FieldShell & { options: Record<string, string> | [string, string][]; placeholder?: string }) {
  const id = useId();
  const entries = Array.isArray(options) ? options : Object.entries(options);
  return (
    <Shell id={id} label={label} hint={hint} error={error} required={required}>
      <select id={id} required={required} aria-invalid={!!error || undefined}
        aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
        className={cx(control, "h-11", error ? "border-danger" : "border-line", className)} {...rest}>
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {entries.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </Shell>
  );
}

export function Textarea({ label, hint, error, required, className, ...rest }: TextareaHTMLAttributes<HTMLTextAreaElement> & FieldShell) {
  const id = useId();
  return (
    <Shell id={id} label={label} hint={hint} error={error} required={required}>
      <textarea id={id} required={required} aria-invalid={!!error || undefined}
        className={cx(control, "py-2", error ? "border-danger" : "border-line", className)} {...rest} />
    </Shell>
  );
}

export function Checkbox({ label, description, ...rest }: InputHTMLAttributes<HTMLInputElement> & { label: ReactNode; description?: ReactNode }) {
  const id = useId();
  return (
    <div className="flex gap-3">
      <input id={id} type="checkbox" className="mt-1 size-5 shrink-0 accent-ink" {...rest} />
      <label htmlFor={id} className="text-sm">
        <span className="font-semibold text-text">{label}</span>
        {description && <span className="mt-0.5 block text-muted">{description}</span>}
      </label>
    </div>
  );
}

/* ---------- Status ---------- */
export const STATUS_LABEL: Record<AssessmentStatus, string> = {
  POTENTIALLY_ELIGIBLE: "Potentially eligible",
  MORE_INFORMATION_REQUIRED: "More information needed",
  NOT_ELIGIBLE: "Does not currently match",
};
const STATUS_STYLE: Record<AssessmentStatus, string> = {
  POTENTIALLY_ELIGIBLE: "bg-match-soft text-match",
  MORE_INFORMATION_REQUIRED: "bg-info-soft text-info",
  NOT_ELIGIBLE: "bg-nomatch-soft text-nomatch",
};
export function StatusBadge({ status }: { status: AssessmentStatus | null | undefined }) {
  const { t } = useLanguage();
  if (!status) return <span className="rounded-full bg-paper px-2.5 py-0.5 text-sm text-muted">{t.ui.notCheckedYet}</span>;
  return <span className={cx("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-sm font-semibold", STATUS_STYLE[status])}>
    <OutcomeGlyph outcome={status === "POTENTIALLY_ELIGIBLE" ? "PASS" : status === "NOT_ELIGIBLE" ? "FAIL" : "UNKNOWN"} />
    {t.ui.statusLabels[status]}
  </span>;
}

export function OutcomeGlyph({ outcome }: { outcome: Outcome }) {
  const path = { PASS: "M4 8.5l2.5 2.5L12 5.5", FAIL: "M5 5l6 6M11 5l-6 6", UNKNOWN: "", NOT_APPLICABLE: "M4.5 8h7" }[outcome];
  return (
    <svg viewBox="0 0 16 16" className="size-3.5" aria-hidden>
      {outcome === "UNKNOWN"
        ? <text x="8" y="12.5" textAnchor="middle" fontSize="12" fontWeight="800" fill="currentColor">?</text>
        : <path d={path} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />}
    </svg>
  );
}

const OUTCOME_STYLE: Record<Outcome, string> = {
  PASS: "border-match text-match", FAIL: "border-nomatch text-nomatch", UNKNOWN: "border-info text-info",
  NOT_APPLICABLE: "border-line text-muted",
};
const OUTCOME_LABEL: Record<Outcome, string> = { PASS: "Matches", FAIL: "Does not match", UNKNOWN: "Needs information", NOT_APPLICABLE: "Does not apply" };
/** The ledger stamp: a round ink mark per condition. */
export function Stamp({ outcome, delay = 0, seed = "" }: { outcome: Outcome; delay?: number; seed?: string }) {
  const { t } = useLanguage();
  const label = t.ui.outcomeLabels[outcome];
  // Hand-stamped look: a small, stable tilt per row instead of perfectly upright marks.
  let h = 0;
  for (const ch of seed || OUTCOME_LABEL[outcome]) h = (h * 31 + ch.charCodeAt(0)) | 0;
  const tilt = (Math.abs(h) % 13) - 6;
  return (
    <span role="img" aria-label={label} style={{ animationDelay: `${delay}ms`, ["--tilt" as string]: `${tilt}deg` }}
      className={cx("stamp grid size-8 shrink-0 place-items-center rounded-full border-2 bg-surface", OUTCOME_STYLE[outcome])}>
      <span className="scale-125"><OutcomeGlyph outcome={outcome} /></span>
    </span>
  );
}

/* ---------- Feedback ---------- */
export function Spinner({ small, label }: { small?: boolean; label?: string }) {
  const { t } = useLanguage();
  return <span role="status" aria-label={label ?? t.ui.loading}
    className={cx("inline-block animate-spin rounded-full border-2 border-current border-t-transparent", small ? "size-4" : "size-6")} />;
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("animate-pulse rounded-control bg-line/70", className)} aria-hidden />;
}

export function PageLoading() {
  return <div className="space-y-4 py-6" aria-busy><Skeleton className="h-9 w-1/3" /><Skeleton className="h-28" /><Skeleton className="h-28" /></div>;
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-card border border-dashed border-line bg-surface px-6 py-10 text-center">
      <h3 className="text-lg">{title}</h3>
      {children && <div className="mx-auto mt-1 max-w-md text-muted">{children}</div>}
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const { t } = useLanguage();
  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-danger/30 bg-danger-soft px-4 py-3 text-danger">
      <span className="font-medium">{message}</span>
      {onRetry && <Button variant="secondary" size="sm" onClick={onRetry}>{t.ui.tryAgain}</Button>}
    </div>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "accent" | "danger"; children: ReactNode }) {
  const style = { info: "border-line bg-surface text-muted", accent: "border-accent/40 bg-accent-soft text-text", danger: "border-danger/30 bg-danger-soft text-danger" }[tone];
  return <div className={cx("rounded-card border px-4 py-3 text-sm", style)}>{children}</div>;
}

export function DemoBadge() {
  const { t } = useLanguage();
  return <span title={t.ui.demoTitle}
    className="rounded-full border border-accent/50 bg-accent-soft px-2 py-0.5 text-xs font-semibold text-[#7A5208]">{t.ui.demoData}</span>;
}

export function Card({ className, children, as: Tag = "section" }: { className?: string; children: ReactNode; as?: "section" | "div" | "article" }) {
  return <Tag className={cx("rounded-card border border-line bg-surface p-5", className)}>{children}</Tag>;
}

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <h1 className="text-3xl tracking-tight">{title}</h1>
        {description && <p className="mt-1 text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Pagination({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (p: number) => void }) {
  const { t } = useLanguage();
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pagination" className="mt-6 flex items-center justify-between gap-3">
      <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>{t.ui.previous}</Button>
      <span className="text-sm text-muted">{fmt(t.ui.pageOf, { page, pages })}</span>
      <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>{t.ui.next}</Button>
    </nav>
  );
}

export function Tag({ children, tone = "plain" }: { children: ReactNode; tone?: "plain" | "ink" | "warn" | "good" | "bad" }) {
  const style = { plain: "bg-paper text-muted", ink: "bg-ink/10 text-ink", warn: "bg-info-soft text-info", good: "bg-match-soft text-match", bad: "bg-danger-soft text-danger" }[tone];
  return <span className={cx("inline-block rounded-md px-2 py-0.5 text-xs font-semibold", style)}>{children}</span>;
}
