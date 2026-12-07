import { useState } from "react";
import { Link } from "react-router-dom";

import { useLanguage, useToast, useVocab } from "@/app/providers";
import { DemoBadge, LinkButton, Stamp, StatusBadge } from "@/components/ui";
import { fmt } from "@/i18n";
import { me } from "@/services/endpoints";
import type { Assessment, SchemeCard } from "@/types/api";
import { cx, fieldLabel, formatDate } from "@/utils/format";

export function SaveButton({ schemeId, saved, onChange }: { schemeId: string; saved: boolean; onChange?: (s: boolean) => void }) {
  const [isSaved, setSaved] = useState(saved);
  const [busy, setBusy] = useState(false);
  const { t } = useLanguage();
  const toast = useToast();
  async function toggle() {
    setBusy(true);
    try {
      if (isSaved) await me.unsave(schemeId); else await me.save(schemeId);
      setSaved(!isSaved);
      onChange?.(!isSaved);
      toast(isSaved ? t.schemes.removedToast : t.schemes.savedToast);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally { setBusy(false); }
  }
  return (
    <button type="button" onClick={toggle} disabled={busy} aria-pressed={isSaved}
      className={cx("inline-flex h-9 items-center gap-1.5 rounded-control border px-3 text-sm font-semibold transition-colors disabled:opacity-60",
        isSaved ? "border-accent bg-accent-soft text-[#7A5208]" : "border-line text-ink hover:border-ink/40")}>
      <svg viewBox="0 0 16 16" className="size-4" aria-hidden><path d="M4 2h8v12l-4-3-4 3z" fill={isSaved ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" /></svg>
      {isSaved ? t.schemes.saved : t.schemes.save}
    </button>
  );
}

export function SchemeCardView({ s, showSave = true, onSavedChange }: { s: SchemeCard; showSave?: boolean; onSavedChange?: (saved: boolean) => void }) {
  const { label } = useVocab();
  const { t } = useLanguage();
  return (
    <article className="flex flex-col rounded-card border border-line bg-surface p-5">
      <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
        <span>{s.government_level === "CENTRAL" ? t.schemes.central : t.schemes.stateLevel}</span><span aria-hidden>/</span><span>{label("categories", s.category)}</span>
        {s.is_demo && <DemoBadge />}
      </div>
      <h3 className="mt-1.5 text-lg leading-snug">
        <Link to={`/schemes/${s.id}`} className="hover:underline">{s.name}</Link>
      </h3>
      <p className="text-sm text-muted">{s.department}</p>
      <p className="mt-3 line-clamp-3 text-[0.95rem]">{s.summary}</p>
      {s.assessment_status !== undefined && (
        <div className="mt-4 space-y-1.5">
          <StatusBadge status={s.assessment_status} />
          {s.assessment_reason && <p className="text-sm text-muted">{s.assessment_reason}</p>}
        </div>
      )}
      <div className="mt-auto flex items-center justify-between gap-2 pt-5">
        <LinkButton to={`/schemes/${s.id}`} variant="secondary" size="sm">{t.schemes.viewDetails}</LinkButton>
        {showSave && s.is_saved !== null && <SaveButton schemeId={s.id} saved={!!s.is_saved} onChange={onSavedChange} />}
      </div>
    </article>
  );
}

/** The condition-by-condition ledger: the product's signature element. */
export function EligibilityLedger({ a }: { a: Assessment }) {
  const { lang, t } = useLanguage();
  const rows = [...a.conditions].sort((x, y) => Number(y.mandatory) - Number(x.mandatory));
  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <StatusBadge status={a.status} />
        <span className="text-sm text-muted">{fmt(t.schemes.ledgerChecked, { date: formatDate(a.assessed_at, true, lang), pv: a.profile_version, rv: a.rule_version })}</span>
      </div>
      <p className="mt-3 text-lg font-semibold text-ink">{a.summary}</p>
      <ul className="mt-4 divide-y divide-dashed divide-line border-y border-line">
        {rows.map((c, i) => (
          <li key={c.id} className="flex items-start gap-3 py-3">
            <Stamp outcome={c.outcome} delay={i * 90} seed={c.id} />
            <div className="min-w-0 flex-1">
              <p className="font-semibold">{c.requirement}</p>
              {c.outcome !== "PASS" && <p className="text-sm text-muted">{c.outcome === "UNKNOWN" ? c.message : c.outcome === "FAIL" ? t.schemes.ledgerFail : t.schemes.ledgerNA}</p>}
              {!c.mandatory && <p className="text-sm text-muted">{t.schemes.ledgerOptional}</p>}
            </div>
            {c.source_ref && <span className="shrink-0 rounded bg-paper px-1.5 py-0.5 text-xs text-muted" title="Source reference">{c.source_ref}</span>}
          </li>
        ))}
      </ul>
      {a.missing_fields.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-card bg-info-soft px-4 py-3">
          <p className="text-info"><strong>{t.schemes.ledgerAddProfile}</strong> {a.missing_fields.map((f) => fieldLabel(f, lang)).join(", ")}</p>
          <LinkButton to="/profile" size="sm" variant="secondary">{t.schemes.ledgerUpdateProfile}</LinkButton>
        </div>
      )}
    </div>
  );
}

/** Register-style row used on the dashboard: one line per scheme, like an entry in a passbook. */
export function SchemeRow({ s }: { s: SchemeCard }) {
  const { t } = useLanguage();
  const outcome = s.assessment_status === "POTENTIALLY_ELIGIBLE" ? "PASS" : s.assessment_status === "NOT_ELIGIBLE" ? "FAIL" : "UNKNOWN";
  return (
    <li className="grid grid-cols-[2.75rem_1fr] items-start gap-x-3 py-3 pr-4 sm:grid-cols-[2.75rem_1fr_auto]">
      <span className="flex justify-center pt-0.5"><Stamp outcome={outcome} seed={s.id} /></span>
      <div className="min-w-0">
        <Link to={`/schemes/${s.id}`} className="font-bold text-ink hover:underline">{s.name}</Link>
        {s.is_demo && <span className="ml-2 align-middle"><DemoBadge /></span>}
        <p className="text-sm text-muted">{s.assessment_reason ?? s.summary}</p>
      </div>
      <div className="col-start-2 mt-2 flex gap-2 sm:col-start-3 sm:mt-0">
        <LinkButton to={`/schemes/${s.id}`} variant="secondary" size="sm">{t.schemes.open}</LinkButton>
        {s.is_saved !== null && <SaveButton schemeId={s.id} saved={!!s.is_saved} />}
      </div>
    </li>
  );
}
