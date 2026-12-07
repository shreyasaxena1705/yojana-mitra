import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { useAuth, useLanguage, useToast, useVocab } from "@/app/providers";
import { Button, Card, EmptyState, ErrorState, LinkButton, Notice, PageLoading, Tag } from "@/components/ui";
import { SchemeCardView, SchemeRow } from "@/features/schemes/components";
import { useAsync } from "@/hooks/useAsync";
import { fmt } from "@/i18n";
import { me, schemes } from "@/services/endpoints";
import type { SchemeCard } from "@/types/api";
import { cx, fieldLabel, formatDate } from "@/utils/format";

type Tab = "potentially_eligible" | "more_information_required" | "not_eligible";

function Register({ items }: { items: SchemeCard[] }) {
  return <ul className="register rounded-[4px] border border-[#D5DCE7]">{items.map((s) => <SchemeRow key={s.id} s={s} />)}</ul>;
}

function KpiCard({
  label, value, tone = "ink", sub, onClick, active,
}: { label: string; value: number | string; tone?: "ink" | "match" | "info" | "muted"; sub?: string; onClick?: () => void; active?: boolean }) {
  const accent = {
    ink: "border-l-ink text-ink",
    match: "border-l-match text-match",
    info: "border-l-info text-info",
    muted: "border-l-line text-text",
  }[tone];
  const inner = (
    <div className={cx(
      "flex h-full flex-col justify-between rounded-card border border-line border-l-4 bg-surface px-4 py-3.5 text-left transition-colors",
      accent,
      onClick && "hover:border-ink/40",
      active && "ring-2 ring-ink/15",
    )}>
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</p>
        <p className="mt-1.5 text-2xl font-extrabold leading-none">{value}</p>
      </div>
      <p className="mt-2 min-h-4 text-xs text-muted">{sub ?? "\u00A0"}</p>
    </div>
  );
  return onClick ? <button type="button" onClick={onClick} className="h-full w-full text-left">{inner}</button> : inner;
}

export function DashboardPage() {
  const { user } = useAuth();
  const { lang, t } = useLanguage();
  const { vocab } = useVocab();
  const toast = useToast();
  const nav = useNavigate();

  const d = useAsync(() => me.dashboard(), [lang]);
  const catalogue = useAsync(() => schemes.list({ page: 1, page_size: 6, sort: "name" }), [lang, user?.id]);
  const [tab, setTab] = useState<Tab>("potentially_eligible");
  const [refreshing, setRefreshing] = useState(false);
  const [query, setQuery] = useState("");

  const tabs: [Tab, string][] = [
    ["potentially_eligible", t.ui.statusLabels.POTENTIALLY_ELIGIBLE],
    ["more_information_required", t.ui.statusLabels.MORE_INFORMATION_REQUIRED],
    ["not_eligible", t.ui.statusLabels.NOT_ELIGIBLE],
  ];

  function searchSubmit(e: FormEvent) {
    e.preventDefault();
    const q = query.trim();
    nav(q ? `/schemes?q=${encodeURIComponent(q)}` : "/schemes");
  }

  if (d.loading && !d.data) return <PageLoading />;
  if (d.error) return <ErrorState message={d.error.message} onRetry={d.reload} />;
  const data = d.data!;
  const counts = data.counts;
  const firstName = (data.profile?.full_name || user?.display_name || "").split(" ")[0];
  const categoryEntries = Object.entries(vocab?.categories ?? {});

  async function recheck() {
    setRefreshing(true);
    try {
      const r = await me.refreshAssessments();
      const unit = r.assessed === 1 ? t.dashboard.schemeOne : t.dashboard.schemeMany;
      toast(r.assessed ? fmt(t.dashboard.checkedCount, { n: r.assessed, unit }) : t.dashboard.upToDate);
      d.reload();
    } catch (e) { toast((e as Error).message, "error"); } finally { setRefreshing(false); }
  }

  /* ---------- Civic Header Banner (clean light gov-portal card, no dark AI block) ---------- */
  const banner = (
    <section className="rounded-card border border-line border-t-4 border-t-ink bg-surface px-6 py-6 sm:px-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl">
          <span className="inline-block rounded border border-ink/20 bg-[#EDF4FA] px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider text-ink">
            {t.dashboard.portalBadge}
          </span>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
            {data.profile ? fmt(t.dashboard.hello, { name: firstName }) : fmt(t.dashboard.welcome, { name: firstName })}
          </h1>
          <p className="mt-1 text-sm text-muted sm:text-base">
            {data.profile
              ? (data.last_assessed_at ? fmt(t.dashboard.lastChecked, { date: formatDate(data.last_assessed_at, true, lang) }) : t.dashboard.noResultsYet)
              : t.dashboard.welcomeDesc}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {data.profile ? (
            <>
              <Button variant="secondary" onClick={recheck} loading={refreshing} disabled={!data.consent_for_matching}>
                {t.dashboard.checkAgain}
              </Button>
              <LinkButton to="/profile">{t.dashboard.editProfile}</LinkButton>
            </>
          ) : (
            <>
              <LinkButton to="/profile/setup">{t.dashboard.emptyProfileAction}</LinkButton>
              <LinkButton to="/schemes" variant="secondary">{t.dashboard.viewAllSchemes}</LinkButton>
            </>
          )}
        </div>
      </div>

      {/* Direct scheme search bar inside dashboard */}
      <form onSubmit={searchSubmit} className="mt-5 flex flex-col gap-2 border-t border-line pt-4 sm:flex-row">
        <label htmlFor="dash-search" className="sr-only">{t.schemes.search}</label>
        <input id="dash-search" type="search" value={query} onChange={(e) => setQuery(e.target.value)}
          placeholder={t.dashboard.searchPlaceholder}
          className="h-11 flex-1 rounded-control border border-line bg-paper px-4 text-text placeholder:text-muted focus:border-ink focus:bg-surface focus:outline-none focus:ring-2 focus:ring-accent/30" />
        <Button type="submit" className="h-11 px-6">
          {t.dashboard.searchBtn}
        </Button>
      </form>
    </section>
  );

  /* ---------- Empty Profile State: Rich Civic Portal View ---------- */
  if (!data.profile) {
    return (
      <div className="space-y-8">
        {banner}

        <section aria-label="Summary" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label={t.dashboard.kpiActive} value={counts.active_schemes} tone="ink" onClick={() => nav("/schemes")} />
          <KpiCard label={t.dashboard.kpiEligible} value="—" tone="match" sub={t.dashboard.kpiProfilePending} onClick={() => nav("/profile/setup")} />
          <KpiCard label={t.dashboard.kpiMoreInfo} value="—" tone="info" sub={t.dashboard.kpiProfilePending} onClick={() => nav("/profile/setup")} />
          <KpiCard label={t.dashboard.kpiSaved} value={counts.saved} tone="muted" onClick={() => nav("/saved")} />
        </section>

        <Card className="border-l-4 border-l-accent">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="max-w-2xl">
              <h2 className="text-xl">{t.dashboard.emptyProfileTitle}</h2>
              <p className="mt-1 text-muted">{t.dashboard.emptyProfileBody}</p>
            </div>
            <LinkButton to="/profile/setup">{t.dashboard.emptyProfileAction}</LinkButton>
          </div>
          <div className="mt-6 border-t border-line pt-5">
            <p className="mb-3 text-xs font-bold uppercase tracking-wider text-muted">{t.dashboard.howItWorksTitle}</p>
            <div className="grid gap-4 md:grid-cols-3">
              {t.dashboard.steps.map(([title, desc]) => (
                <div key={title} className="rounded-control border border-line bg-paper p-4">
                  <p className="font-bold text-ink">{title}</p>
                  <p className="mt-1 text-sm text-muted">{desc}</p>
                </div>
              ))}
            </div>
          </div>
        </Card>

        {categoryEntries.length > 0 && (
          <section aria-labelledby="cats">
            <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
              <div>
                <h2 id="cats" className="text-xl">{t.dashboard.browseCategoriesTitle}</h2>
                <p className="text-sm text-muted">{t.dashboard.browseCategoriesSub}</p>
              </div>
              <Link to="/schemes" className="text-sm font-semibold text-ink underline">{t.dashboard.viewAllSchemes}</Link>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {categoryEntries.map(([code, label]) => (
                <Link key={code} to={`/schemes?category=${code}`}
                  className="flex items-center justify-between rounded-card border border-line bg-surface px-4 py-3.5 font-semibold text-ink transition-colors hover:border-ink">
                  <span>{label}</span>
                  <span aria-hidden className="text-muted">→</span>
                </Link>
              ))}
            </div>
          </section>
        )}

        <section aria-labelledby="featured">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 id="featured" className="text-xl">{t.dashboard.featuredSchemesTitle}</h2>
              <p className="text-sm text-muted">{t.dashboard.featuredSchemesSub}</p>
            </div>
            <Link to="/schemes" className="text-sm font-semibold text-ink underline">{t.dashboard.viewAllSchemes}</Link>
          </div>
          {catalogue.data && catalogue.data.items.length > 0 ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {catalogue.data.items.map((s) => <SchemeCardView key={s.id} s={s} />)}
            </div>
          ) : (
            <EmptyState title={t.schemes.noMatchEmpty} />
          )}
        </section>
      </div>
    );
  }

  /* ---------- Profile Exists: Full Citizen Portal Dashboard ---------- */
  const current = data[tab];
  const totalChecked = counts.POTENTIALLY_ELIGIBLE + counts.MORE_INFORMATION_REQUIRED + counts.NOT_ELIGIBLE;
  const pluralScheme = (n: number) => `${n} ${n === 1 ? t.dashboard.schemeOne : t.dashboard.schemeMany}`;

  return (
    <div className="space-y-8">
      {banner}

      <section aria-label="Summary" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label={t.dashboard.kpiActive} value={counts.active_schemes} tone="ink" onClick={() => nav("/schemes")} />
        <KpiCard label={t.dashboard.kpiEligible} value={counts.POTENTIALLY_ELIGIBLE} tone="match"
          active={tab === "potentially_eligible"} onClick={() => setTab("potentially_eligible")} />
        <KpiCard label={t.dashboard.kpiMoreInfo} value={counts.MORE_INFORMATION_REQUIRED} tone="info"
          active={tab === "more_information_required"} onClick={() => setTab("more_information_required")} />
        <KpiCard label={t.dashboard.kpiSaved} value={counts.saved} tone="muted" onClick={() => nav("/saved")} />
      </section>

      {!data.consent_for_matching && (
        <Notice tone="accent">
          {t.dashboard.consentOff}{" "}
          <Link to="/profile" className="font-semibold underline">{t.dashboard.reviewProfileLink}</Link>{" "}
          {t.dashboard.toTurnOn}
        </Notice>
      )}

      <div className="grid items-start gap-8 lg:grid-cols-[1fr_310px]">
        <div className="min-w-0 space-y-8">
          <section aria-labelledby="results-head" className="rounded-card border border-line bg-surface p-5">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="results-head" className="text-xl">{t.dashboard.resultsSectionTitle}</h2>
              <p className="text-sm text-muted">
                {t.dashboard.summaryWeChecked} {pluralScheme(totalChecked)} {t.dashboard.summaryAgainst}{" "}
                <strong className="text-match">{counts.POTENTIALLY_ELIGIBLE} {t.dashboard.summaryMayFit}</strong>,{" "}
                <strong className="text-info">{counts.MORE_INFORMATION_REQUIRED} {counts.MORE_INFORMATION_REQUIRED === 1 ? t.dashboard.summaryNeedDetailSingular : t.dashboard.summaryNeedDetailPlural}</strong>,{" "}
                <strong className="text-nomatch">{counts.NOT_ELIGIBLE} {counts.NOT_ELIGIBLE === 1 ? t.dashboard.summaryDontFitSingular : t.dashboard.summaryDontFitPlural}</strong>.
              </p>
            </div>

            <div role="tablist" aria-label="Result groups" className="mt-4 flex flex-wrap gap-x-6 border-b border-line">
              {tabs.map(([k, l]) => (
                <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
                  className={cx("-mb-px border-b-[3px] pb-2.5 pt-1 text-sm font-semibold sm:text-base",
                    tab === k ? "border-ink text-ink" : "border-transparent text-muted hover:text-ink")}>
                  {l} <span className="ml-1 rounded bg-paper px-1.5 py-0.5 text-xs text-muted">{counts[k.toUpperCase() as keyof typeof counts] ?? 0}</span>
                </button>
              ))}
            </div>

            <div className="mt-4">
              {current.length ? <Register items={current} /> : (
                <EmptyState title={t.dashboard.nothingInGroup}
                  action={<LinkButton to="/schemes" variant="secondary">{t.dashboard.browseAllSchemes}</LinkButton>}>
                  {tab === "potentially_eligible" ? t.dashboard.emptyEligible
                    : tab === "more_information_required" ? t.dashboard.emptyMoreInfo
                    : t.dashboard.emptyNotEligible}
                </EmptyState>
              )}
            </div>
          </section>

          {data.recently_updated.length > 0 && (
            <section aria-labelledby="recent" className="rounded-card border border-line bg-surface p-5">
              <h2 id="recent" className="mb-1 text-xl">{t.dashboard.recentlyUpdatedTitle}</h2>
              <p className="mb-4 text-sm text-muted">{t.dashboard.recentlyUpdatedDesc}</p>
              <Register items={data.recently_updated} />
            </section>
          )}

          <section aria-labelledby="saved" className="rounded-card border border-line bg-surface p-5">
            <div className="mb-4 flex items-center justify-between gap-2">
              <h2 id="saved" className="text-xl">{t.dashboard.savedTitle}</h2>
              {data.saved.length > 0 && <Link to="/saved" className="text-sm font-semibold text-ink underline">{t.dashboard.viewAllSchemes}</Link>}
            </div>
            {data.saved.length ? <Register items={data.saved} /> : (
              <EmptyState title={t.dashboard.noSavedTitle}>{t.dashboard.noSavedBody}</EmptyState>
            )}
          </section>
        </div>

        {/* Authentic civic portal sidebar */}
        <aside className="space-y-5">
          <Card>
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base">{t.dashboard.profileCardTitle}</h2>
              <Tag tone={data.consent_for_matching ? "good" : "warn"}>
                {data.consent_for_matching ? t.dashboard.consentActiveBadge : t.dashboard.consentOffBadge}
              </Tag>
            </div>
            <p className="mt-2 text-sm font-semibold text-ink">{fmt(t.dashboard.profileFilled, { percent: data.completion.percent })}</p>
            <div className="mt-1.5 h-2 rounded-full bg-line" role="progressbar" aria-valuenow={data.completion.percent} aria-valuemin={0} aria-valuemax={100}
              aria-label={fmt(t.dashboard.profileFilled, { percent: data.completion.percent })}>
              <div className="h-2 rounded-full bg-accent" style={{ width: `${data.completion.percent}%` }} />
            </div>
            {data.completion.missing.length > 0 ? (
              <p className="mt-2.5 text-sm text-muted">{t.dashboard.missingPrefix} {data.completion.missing.map((f) => fieldLabel(f, lang)).join(", ")}.</p>
            ) : (
              <p className="mt-2.5 text-sm text-muted">{t.dashboard.allDetailsProvided}</p>
            )}
            <LinkButton to="/profile" variant="secondary" size="sm" className="mt-4 w-full">{t.dashboard.editProfile}</LinkButton>
          </Card>

          {categoryEntries.length > 0 && (
            <Card>
              <h2 className="text-base">{t.dashboard.quickLinksTitle}</h2>
              <ul className="mt-3 divide-y divide-line text-sm">
                {categoryEntries.slice(0, 6).map(([code, label]) => (
                  <li key={code}>
                    <Link to={`/schemes?category=${code}`} className="flex items-center justify-between py-2 font-medium text-ink hover:underline">
                      <span>{label}</span>
                      <span aria-hidden className="text-muted">→</span>
                    </Link>
                  </li>
                ))}
              </ul>
              <Link to="/schemes" className="mt-3 inline-block text-sm font-semibold text-ink underline">{t.dashboard.viewAllSchemes}</Link>
            </Card>
          )}

          <Card>
            <h2 className="text-base">{t.dashboard.assistantCardTitle}</h2>
            <p className="mt-1 text-sm text-muted">{t.dashboard.assistantCardBody}</p>
            <LinkButton to="/assistant" variant="secondary" size="sm" className="mt-3 w-full">{t.dashboard.assistantCardBtn}</LinkButton>
          </Card>

          <div className="rounded-card border border-line border-l-4 border-l-accent bg-surface p-4">
            <h2 className="text-sm font-bold text-ink">{t.dashboard.safetyCardTitle}</h2>
            <p className="mt-1 text-xs leading-relaxed text-muted">{t.dashboard.safetyCardBody}</p>
          </div>
        </aside>
      </div>
    </div>
  );
}
