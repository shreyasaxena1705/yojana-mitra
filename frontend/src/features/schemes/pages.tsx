import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { useAuth, useLanguage, useToast, useVocab } from "@/app/providers";
import {
  Button, Card, DemoBadge, EmptyState, ErrorState, Input, LinkButton, Notice, PageHeader, PageLoading, Pagination,
  Select, Skeleton,
} from "@/components/ui";
import { EligibilityLedger, SaveButton, SchemeCardView } from "@/features/schemes/components";
import { useAsync } from "@/hooks/useAsync";
import { fmt } from "@/i18n";
import { chat, me, schemes } from "@/services/endpoints";
import { formatDate } from "@/utils/format";

const PAGE_SIZE = 12;

export function SchemeListPage() {
  const { user } = useAuth();
  const { lang, t } = useLanguage();
  const { vocab } = useVocab();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const page = Number(params.get("page") ?? 1);
  const filters = {
    q: params.get("q") ?? "", category: params.get("category") ?? "", state: params.get("state") ?? "",
    government_level: params.get("government_level") ?? "", assessment_status: params.get("assessment_status") ?? "",
    sort: params.get("sort") ?? "name",
  };

  // Debounced search box -> URL
  useEffect(() => {
    const timer = setTimeout(() => { if (q !== filters.q) update({ q }); }, 350);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);

  function update(patch: Record<string, string | number>) {
    const next = new URLSearchParams(params);
    Object.entries(patch).forEach(([k, v]) => (v === "" ? next.delete(k) : next.set(k, String(v))));
    if (!("page" in patch)) next.delete("page");
    setParams(next, { replace: true });
  }

  const key = params.toString();
  const list = useAsync(() => schemes.list({ ...filters, page, page_size: PAGE_SIZE }), [key, user?.id, lang]);
  const anyFilter = Object.entries(filters).some(([k, v]) => k !== "sort" && v);

  return (
    <div>
      <PageHeader title={t.schemes.pageTitle} description={t.schemes.pageDesc} />
      <div className="grid gap-4 rounded-card border border-line bg-surface p-4 md:grid-cols-6">
        <div className="md:col-span-2"><Input label={t.schemes.search} type="search" placeholder={t.schemes.searchPlaceholder} value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <Select label={t.schemes.category} value={filters.category} placeholder={t.schemes.allCategories} options={vocab?.categories ?? {}} onChange={(e) => update({ category: e.target.value })} />
        <Select label={t.schemes.state} value={filters.state} placeholder={t.schemes.allStates} options={vocab?.states ?? {}} onChange={(e) => update({ state: e.target.value })} />
        <Select label={t.schemes.level} value={filters.government_level} placeholder={t.schemes.allLevels} options={{ CENTRAL: t.schemes.central, STATE: t.schemes.stateLevel }} onChange={(e) => update({ government_level: e.target.value })} />
        <Select label={t.schemes.sortBy} value={filters.sort} options={{ name: t.schemes.sortNameAsc, "-name": t.schemes.sortNameDesc, updated: t.schemes.sortUpdated, verified: t.schemes.sortVerified }} onChange={(e) => update({ sort: e.target.value })} />
        {user && (
          <div className="md:col-span-2">
            <Select label={t.schemes.yourResult} value={filters.assessment_status} placeholder={t.schemes.anyResult} onChange={(e) => update({ assessment_status: e.target.value })}
              options={t.ui.statusLabels} />
          </div>
        )}
        {anyFilter && <div className="flex items-end md:col-span-1"><Button variant="ghost" onClick={() => { setQ(""); setParams({}, { replace: true }); }}>{t.schemes.clearFilters}</Button></div>}
      </div>

      <div className="mt-6" aria-live="polite">
        {list.error ? <ErrorState message={list.error.message} onRetry={list.reload} />
          : list.loading && !list.data ? <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-56" />)}</div>
          : list.data && list.data.items.length === 0 ? (
            <EmptyState title={t.schemes.noMatchTitle} action={anyFilter ? <Button variant="secondary" onClick={() => { setQ(""); setParams({}); }}>{t.schemes.clearFilters}</Button> : undefined}>
              {anyFilter ? t.schemes.noMatchFiltered : t.schemes.noMatchEmpty}
            </EmptyState>
          ) : list.data && (
            <>
              <p className="mb-3 text-sm text-muted">{fmt(list.data.total === 1 ? t.schemes.countOne : t.schemes.countMany, { n: list.data.total })}</p>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{list.data.items.map((s) => <SchemeCardView key={s.id} s={s} />)}</div>
              <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onPage={(p) => update({ page: p })} />
            </>
          )}
      </div>
    </div>
  );
}

export function SchemeDetailPage() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const { lang, t } = useLanguage();
  const { label } = useVocab();
  const nav = useNavigate();
  const toast = useToast();
  const d = useAsync(() => schemes.get(id), [id, user?.id, lang]);
  const [asking, setAsking] = useState(false);

  if (d.loading) return <PageLoading />;
  if (d.error) return d.error.status === 404
    ? <EmptyState title={t.schemes.notFoundTitle} action={<LinkButton to="/schemes">{t.schemes.backToSchemes}</LinkButton>}>{t.schemes.archivedMsg}</EmptyState>
    : <ErrorState message={d.error.message} onRetry={d.reload} />;
  const s = d.data!;

  async function ask() {
    setAsking(true);
    try { const session = await chat.create(s.id); nav(`/assistant/${session.id}`); }
    catch (e) { toast((e as Error).message, "error"); setAsking(false); }
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_320px]">
      <div className="min-w-0 space-y-8">
        <header>
          <Link to="/schemes" className="text-sm text-muted underline">{t.schemes.allSchemesLink}</Link>
          <div className="mt-3 flex flex-wrap items-center gap-2 text-sm text-muted">
            <span>{s.government_level === "CENTRAL" ? t.schemes.centralGov : t.schemes.stateGov}</span>
            <span aria-hidden>/</span><span>{label("categories", s.category)}</span>
            {s.is_demo && <DemoBadge />}
          </div>
          <h1 className="mt-1 text-3xl tracking-tight sm:text-4xl">{s.name}</h1>
          <p className="mt-1 text-muted">{s.department}</p>
          {s.is_demo && <div className="mt-4"><Notice tone="accent">{t.schemes.demoBanner}</Notice></div>}
        </header>

        <section aria-labelledby="about"><h2 id="about" className="text-xl">{t.schemes.aboutTitle}</h2><p className="mt-2 max-w-prose">{s.summary || t.schemes.noSummary}</p></section>

        <section aria-labelledby="result">
          <h2 id="result" className="mb-3 text-xl">{t.schemes.yourEligibility}</h2>
          <Card>
            {!user ? (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p>{t.schemes.signInToCheck}</p>
                <LinkButton to="/login" state={{ from: `/schemes/${s.id}` }}>{t.nav.signIn}</LinkButton>
              </div>
            ) : s.assessment ? <EligibilityLedger a={s.assessment} />
              : !s.has_active_rules ? <p className="text-muted">{t.schemes.noRulesYet}</p>
              : <div className="flex flex-wrap items-center justify-between gap-3"><p>{t.schemes.notCheckedCompleteProfile}</p><LinkButton to="/profile">{t.schemes.openProfile}</LinkButton></div>}
          </Card>
        </section>

        <section aria-labelledby="who"><h2 id="who" className="text-xl">{t.schemes.whoQualifies}</h2><p className="mt-2 max-w-prose whitespace-pre-line">{s.eligibility_summary || t.schemes.notPublishedYet}</p></section>

        <section aria-labelledby="benefits">
          <h2 id="benefits" className="text-xl">{t.schemes.benefitsTitle}</h2>
          {s.benefits.length ? (
            <ul className="mt-3 space-y-3">
              {s.benefits.map((b, i) => (
                <li key={i} className="rounded-card border border-line bg-surface p-4">
                  <p className="font-semibold">{b.title}{b.amount && <span className="ml-2 text-ink">{b.amount}</span>}</p>
                  {b.conditions && <p className="text-sm text-muted">{b.conditions}</p>}
                </li>
              ))}
            </ul>
          ) : <p className="mt-2 text-muted">{t.schemes.noBenefits}</p>}
        </section>

        <section aria-labelledby="docs">
          <h2 id="docs" className="text-xl">{t.schemes.docsTitle}</h2>
          {s.required_documents.length ? (
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {s.required_documents.map((doc) => <li key={doc} className="flex gap-2 rounded-control bg-surface px-3 py-2 ring-1 ring-line"><span aria-hidden className="text-accent">▪</span>{doc}</li>)}
            </ul>
          ) : <p className="mt-2 text-muted">{t.schemes.noDocs}</p>}
          <p className="mt-2 text-sm text-muted">{t.schemes.docsWarning}</p>
        </section>

        <section aria-labelledby="apply">
          <h2 id="apply" className="text-xl">{t.schemes.applyTitle}</h2>
          {s.application_steps.length ? (
            <ol className="mt-3 space-y-3">
              {s.application_steps.map((step, i) => (
                <li key={i} className="flex gap-3"><span className="grid size-7 shrink-0 place-items-center rounded-full bg-ink text-sm font-bold text-white">{i + 1}</span><span className="pt-0.5">{step}</span></li>
              ))}
            </ol>
          ) : <p className="mt-2 text-muted">{t.schemes.noApplySteps}</p>}
          {s.official_url
            ? <a href={s.official_url} target="_blank" rel="noopener noreferrer" className="mt-4 inline-flex h-11 items-center rounded-control bg-ink px-5 font-semibold text-white hover:bg-ink-soft">{t.schemes.officialApplyLink}</a>
            : <p className="mt-3 text-sm text-muted">{t.schemes.noOfficialLink}</p>}
        </section>
      </div>

      <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
        <Card>
          <div className="flex flex-col gap-3">
            {user && <SaveButton schemeId={s.id} saved={!!s.is_saved} />}
            <Button variant={user ? "primary" : "secondary"} onClick={user ? ask : () => nav("/login", { state: { from: `/schemes/${s.id}` } })} loading={asking}>
              {t.schemes.askAssistant}
            </Button>
          </div>
        </Card>
        <Card>
          <h2 className="text-base">{t.schemes.sourcesTitle}</h2>
          <p className="mt-1 text-sm text-muted">{t.schemes.lastVerified} {formatDate(s.last_verified_at, false, lang)}</p>
          {s.content_changed_at && <p className="text-sm text-muted">{t.schemes.lastChanged} {formatDate(s.content_changed_at, false, lang)}</p>}
          {s.sources.length ? (
            <ul className="mt-3 space-y-3 text-sm">
              {s.sources.map((src) => (
                <li key={src.document_version_id} className="border-t border-line pt-3">
                  <p className="font-semibold">{src.title}</p>
                  <p className="text-muted">{src.issuer}</p>
                  <p className="text-muted">{t.schemes.versionPrefix} {src.version_label}{src.publication_date && `, ${t.schemes.publishedPrefix} ${formatDate(src.publication_date, false, lang)}`}</p>
                  {src.url && <a href={src.url} target="_blank" rel="noopener noreferrer" className="text-ink underline">{t.schemes.officialDoc}</a>}
                </li>
              ))}
            </ul>
          ) : <p className="mt-2 text-sm text-muted">{t.schemes.noSources}</p>}
        </Card>
      </aside>
    </div>
  );
}

export function SavedPage() {
  const { lang, t } = useLanguage();
  const list = useAsync(() => me.saved(), [lang]);
  if (list.loading) return <PageLoading />;
  if (list.error) return <ErrorState message={list.error.message} onRetry={list.reload} />;
  return (
    <div>
      <PageHeader title={t.schemes.savedPageTitle} description={t.schemes.savedPageDesc} />
      {list.data!.items.length === 0
        ? <EmptyState title={t.schemes.nothingSavedTitle} action={<LinkButton to="/schemes">{t.nav.browseSchemes}</LinkButton>}>{t.schemes.nothingSavedBody}</EmptyState>
        : <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {list.data!.items.map((s) => <SchemeCardView key={s.id} s={s} onSavedChange={(saved) => { if (!saved) list.reload(); }} />)}
          </div>}
    </div>
  );
}
