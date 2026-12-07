import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { useLanguage, useToast, useVocab } from "@/app/providers";
import { Button, Card, Checkbox, ErrorState, Input, Notice, PageHeader, PageLoading, Select } from "@/components/ui";
import { useAction, useAsync } from "@/hooks/useAsync";
import { me } from "@/services/endpoints";
import type { Profile } from "@/types/api";
import { cx, formatDate } from "@/utils/format";

const EMPTY: Profile = {
  full_name: "", date_of_birth: null, gender: "NOT_PROVIDED", state_code: null, district_code: null,
  location_type: "UNKNOWN", occupation_code: null, education_level: null, annual_family_income_band: null,
  annual_family_income: null, social_category: "NOT_PROVIDED", disability_status: "NOT_PROVIDED",
  landholding_band: null, farmer_type: null, consent_for_matching: false,
};
const DRAFT_KEY = "ym-profile-draft";

function loadDraft(): Profile | null {
  try { const raw = localStorage.getItem(DRAFT_KEY); return raw ? JSON.parse(raw) : null; } catch { return null; }
}
function storeDraft(p: Profile | null) {
  try { if (p) localStorage.setItem(DRAFT_KEY, JSON.stringify(p)); else localStorage.removeItem(DRAFT_KEY); } catch { /* storage unavailable */ }
}
const orNull = (v: string) => (v === "" ? null : v);

export function ProfileWizard({ mode }: { mode: "setup" | "edit" }) {
  const nav = useNavigate();
  const toast = useToast();
  const { lang, t } = useLanguage();
  const { vocab, label } = useVocab();
  const existing = useAsync(() => me.profile(), []);
  const [p, setP] = useState<Profile>(EMPTY);
  const [step, setStep] = useState(0);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const save = useAction(me.saveProfile);

  useEffect(() => {
    if (existing.loading) return;
    const draft = mode === "setup" ? loadDraft() : null;
    const base = existing.data?.profile;
    setP(draft ?? (base ? { ...EMPTY, ...base } : EMPTY));
    if (mode === "edit" && base) setStep(4);
  }, [existing.loading, existing.data, mode]);

  useEffect(() => { if (mode === "setup" && p !== EMPTY) storeDraft(p); }, [p, mode]);

  if (existing.loading || !vocab) return <PageLoading />;
  if (existing.error) return <ErrorState message={existing.error.message} onRetry={existing.reload} />;

  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => { setP((x) => ({ ...x, [k]: v })); setErrors((e) => ({ ...e, [k]: "" })); };

  function validateStep(s: number): boolean {
    const e: Record<string, string> = {};
    if (s === 0) {
      if (p.full_name.trim().length < 2) e.full_name = t.profile.errName;
      if (p.date_of_birth && new Date(p.date_of_birth) > new Date()) e.date_of_birth = t.profile.errDob;
    }
    if (s === 2 && p.annual_family_income !== null && p.annual_family_income < 0) e.annual_family_income = t.profile.errIncome;
    if (s === 4 && !p.consent_for_matching) e.consent_for_matching = t.profile.errConsent;
    setErrors(e);
    return !Object.values(e).some(Boolean);
  }

  async function submit() {
    if (!validateStep(4)) return;
    const r = await save.run(p);
    if (!r) return; // save.error is rendered below; field errors merge in via err()
    storeDraft(null);
    toast(r.changed ? t.profile.savedToast : t.profile.noChangesToast);
    nav("/dashboard");
  }
  const serverErrors = save.error?.fieldErrors() ?? {};
  const err = (k: string) => errors[k] || serverErrors[k];

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={mode === "setup" ? t.profile.setupTitle : t.profile.editTitle} description={t.profile.pageDesc} />

      <ol className="mb-6 flex flex-wrap gap-x-5 gap-y-2" aria-label="Progress">
        {t.profile.steps.map((s, i) => (
          <li key={s}>
            <button type="button" onClick={() => (i < step || validateStep(step)) && setStep(i)}
              aria-current={i === step ? "step" : undefined}
              className={cx("flex items-center gap-2 text-sm font-semibold", i === step ? "text-ink" : i < step ? "text-match" : "text-muted")}>
              <span className={cx("grid size-6 place-items-center rounded-full border-2 text-xs",
                i === step ? "border-ink bg-ink text-white" : i < step ? "border-match" : "border-line")}>{i + 1}</span>
              {s}
            </button>
          </li>
        ))}
      </ol>

      <Card>
        <form onSubmit={(e) => { e.preventDefault(); if (step === 4) void submit(); else if (validateStep(step)) setStep(step + 1); }}
          className="space-y-5" noValidate>
          {step === 0 && (
            <>
              <Input label={t.profile.fullName} value={p.full_name} onChange={(e) => set("full_name", e.target.value)} error={err("full_name")} required autoComplete="name" />
              <Input label={t.profile.dob} type="date" max={new Date().toISOString().slice(0, 10)} value={p.date_of_birth ?? ""}
                onChange={(e) => set("date_of_birth", orNull(e.target.value))} error={err("date_of_birth")} hint={t.profile.dobHint} />
              <Select label={t.profile.gender} value={p.gender} onChange={(e) => set("gender", e.target.value)} options={vocab.genders} hint={t.profile.genderHint} />
            </>
          )}
          {step === 1 && (
            <>
              <Select label={t.profile.state} value={p.state_code ?? ""} placeholder={t.profile.statePlaceholder}
                onChange={(e) => set("state_code", orNull(e.target.value))} options={vocab.states} error={err("state_code")} />
              <Input label={t.profile.district} value={p.district_code ?? ""} maxLength={16}
                onChange={(e) => set("district_code", orNull(e.target.value.toUpperCase().replace(/[^A-Z0-9_]/g, "")))}
                hint={t.profile.districtHint} error={err("district_code")} />
              <Select label={t.profile.locationType} value={p.location_type}
                onChange={(e) => set("location_type", e.target.value)} options={vocab.location_types} />
            </>
          )}
          {step === 2 && (
            <>
              <Select label={t.profile.occupation} value={p.occupation_code ?? ""} placeholder={t.profile.occupationPlaceholder}
                onChange={(e) => set("occupation_code", orNull(e.target.value))} options={vocab.occupations} />
              <Select label={t.profile.education} value={p.education_level ?? ""} placeholder={t.profile.educationPlaceholder}
                onChange={(e) => set("education_level", orNull(e.target.value))} options={vocab.education_levels} />
              <Select label={t.profile.incomeBand} value={p.annual_family_income_band ?? ""} placeholder={t.profile.incomePlaceholder}
                onChange={(e) => set("annual_family_income_band", orNull(e.target.value))} options={vocab.income_bands} hint={t.profile.incomeHint} />
              <Input label={t.profile.exactIncome} type="number" inputMode="numeric" min={0}
                value={p.annual_family_income ?? ""} error={err("annual_family_income")}
                onChange={(e) => set("annual_family_income", e.target.value === "" ? null : Math.max(0, Number(e.target.value)))} />
            </>
          )}
          {step === 3 && (
            <>
              <Notice>{t.profile.optionalNotice}</Notice>
              <Select label={t.profile.socialCategory} value={p.social_category} onChange={(e) => set("social_category", e.target.value)} options={vocab.social_categories}
                hint={t.profile.socialCategoryHint} />
              <Select label={t.profile.disability} value={p.disability_status} onChange={(e) => set("disability_status", e.target.value)} options={vocab.disability}
                hint={t.profile.disabilityHint} />
              {(p.occupation_code === "FARMER" || p.occupation_code === "AGRICULTURAL_WORKER") && (
                <>
                  <Select label={t.profile.landholding} value={p.landholding_band ?? ""} placeholder={t.profile.landholdingPlaceholder}
                    onChange={(e) => set("landholding_band", orNull(e.target.value))} options={vocab.landholding_bands} />
                  <Select label={t.profile.farmerType} value={p.farmer_type ?? ""} placeholder={t.profile.farmerTypePlaceholder}
                    onChange={(e) => set("farmer_type", orNull(e.target.value))} options={vocab.farmer_types} />
                </>
              )}
            </>
          )}
          {step === 4 && (
            <>
              <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
                {([
                  [t.profile.reviewLabels.fullName, p.full_name || "—"],
                  [t.profile.reviewLabels.dob, p.date_of_birth ? formatDate(p.date_of_birth, false, lang) : t.ui.notProvided],
                  [t.profile.reviewLabels.gender, label("genders", p.gender)],
                  [t.profile.reviewLabels.state, label("states", p.state_code)],
                  [t.profile.reviewLabels.district, p.district_code ?? t.ui.notProvided],
                  [t.profile.reviewLabels.area, label("location_types", p.location_type)],
                  [t.profile.reviewLabels.occupation, label("occupations", p.occupation_code)],
                  [t.profile.reviewLabels.education, label("education_levels", p.education_level)],
                  [t.profile.reviewLabels.income, p.annual_family_income !== null ? `₹${p.annual_family_income.toLocaleString("en-IN")}` : label("income_bands", p.annual_family_income_band)],
                  [t.profile.reviewLabels.socialCategory, label("social_categories", p.social_category)],
                  [t.profile.reviewLabels.disability, label("disability", p.disability_status)],
                  ...(p.landholding_band ? [[t.profile.reviewLabels.landholding, label("landholding_bands", p.landholding_band)]] : []),
                ] as [string, string][]).map(([k, v], i) => (
                  <div key={k} className="border-b border-line pb-2">
                    <dt className="text-sm text-muted">{k}</dt>
                    <dd className="flex items-center justify-between gap-2 font-semibold">
                      {v}
                      <button type="button" className="text-sm font-medium text-ink underline"
                        onClick={() => setStep(i < 3 ? 0 : i < 6 ? 1 : i < 9 ? 2 : 3)}>{t.profile.edit}</button>
                    </dd>
                  </div>
                ))}
              </dl>
              <div className={cx("rounded-card border p-4", err("consent_for_matching") ? "border-danger" : "border-line")}>
                <Checkbox checked={p.consent_for_matching} onChange={(e) => set("consent_for_matching", e.target.checked)}
                  label={t.profile.consentLabel} description={t.profile.consentDesc} />
                {err("consent_for_matching") && <p className="mt-2 text-sm font-medium text-danger">{err("consent_for_matching")}</p>}
              </div>
              {save.error && !save.error.details.length && <ErrorState message={save.error.message} />}
              {save.error?.details.length ? <ErrorState message={t.profile.fixDetailsErr} /> : null}
            </>
          )}
          <div className="flex justify-between gap-3 border-t border-line pt-5">
            <Button type="button" variant="ghost" disabled={step === 0} onClick={() => setStep(step - 1)}>{t.profile.back}</Button>
            {step < 4 ? <Button type="submit">{t.profile.continue}</Button> : <Button type="submit" loading={save.pending}>{t.profile.saveProfile}</Button>}
          </div>
        </form>
      </Card>
      {mode === "setup" && <p className="mt-3 text-sm text-muted">{t.profile.draftNotice}</p>}
    </div>
  );
}
