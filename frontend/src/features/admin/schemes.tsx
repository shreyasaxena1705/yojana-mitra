import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { useAuth, useToast, useVocab } from "@/app/providers";
import {
  Button, Card, Checkbox, EmptyState, ErrorState, Input, LinkButton, Notice, PageHeader, PageLoading, Pagination,
  Select, Stamp, StatusBadge, Textarea,
} from "@/components/ui";
import { JsonEditor, parseJson, StateTag, Table, Td } from "@/features/admin/shared";
import { useAction, useAsync } from "@/hooks/useAsync";
import { ApiError } from "@/services/apiClient";
import { admin } from "@/services/endpoints";
import type { AssessmentStatus, Benefit, Rule } from "@/types/api";
import { formatDate } from "@/utils/format";

/* ---------------- Overview ---------------- */
export function AdminOverviewPage() {
  const o = useAsync(() => admin.overview(), []);
  if (o.loading) return <PageLoading />;
  if (o.error) return <ErrorState message={o.error.message} onRetry={o.reload} />;
  const d = o.data!;
  const tiles: [string, number, string][] = [
    ["Active schemes", d.schemes.ACTIVE ?? 0, "/admin/schemes"],
    ["Draft schemes", d.schemes.DRAFT ?? 0, "/admin/schemes"],
    ["Active documents", d.active_documents, "/admin/documents"],
    ["Documents to review", d.pending_reviews.document_versions, "/admin/documents"],
    ["Policy changes to review", d.pending_reviews.policy_changes, "/admin/policy-changes"],
    ["Rules to review", d.pending_reviews.rules, "/admin/rules"],
    ["Failed processing jobs", d.failed_jobs, "/admin/documents"],
    ["Jobs running", d.running_jobs, "/admin/documents"],
  ];
  return (
    <div>
      <PageHeader title="Overview" />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {tiles.map(([label, n, to]) => (
          <Link key={label} to={to} className="rounded-card border border-line bg-surface p-4 hover:border-ink/40">
            <span className={`block text-3xl font-extrabold ${label.startsWith("Failed") && n ? "text-danger" : "text-ink"}`}>{n}</span>
            <span className="text-sm font-semibold">{label}</span>
          </Link>
        ))}
      </div>
      <h2 className="mb-3 mt-10 text-xl">Recent actions</h2>
      {d.recent_actions.length ? (
        <Table head={["When", "Action", "Target"]}>
          {d.recent_actions.map((a, i) => (
            <tr key={i}><Td>{formatDate(a.created_at, true)}</Td><Td><StateTag value={a.action} /></Td><Td className="text-muted">{a.target_type} {a.target_id?.slice(0, 8)}</Td></tr>
          ))}
        </Table>
      ) : <EmptyState title="No actions recorded yet" />}
    </div>
  );
}

/* ---------------- Scheme catalogue ---------------- */
export function AdminSchemesPage() {
  const { user } = useAuth();
  const { vocab } = useVocab();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const list = useAsync(() => admin.schemes({ q, status, page }), [q, status, page]);
  return (
    <div>
      <PageHeader title="Schemes" description="Only schemes verified against an official source should be activated."
        actions={user?.role === "ADMIN" && <LinkButton to="/admin/schemes/new">Add scheme</LinkButton>} />
      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        <Input label="Search" type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <Select label="Status" value={status} placeholder="All" options={{ DRAFT: "Draft", ACTIVE: "Active", ARCHIVED: "Archived" }} onChange={(e) => { setStatus(e.target.value); setPage(1); }} />
      </div>
      {list.error ? <ErrorState message={list.error.message} onRetry={list.reload} /> : list.loading && !list.data ? <PageLoading /> : (
        <>
          <Table head={["Scheme", "Category", "Status", "Rules", "Verified"]}
            empty={list.data!.items.length === 0 && <p className="p-6 text-center text-muted">No schemes found.</p>}>
            {list.data!.items.map((s) => (
              <tr key={s.id}>
                <Td><Link to={`/admin/schemes/${s.id}`} className="font-semibold text-ink hover:underline">{s.name}</Link><div className="text-muted">{s.scheme_code}{s.is_demo && " (demo)"}</div></Td>
                <Td>{vocab?.categories[s.category] ?? s.category}</Td>
                <Td><StateTag value={s.status} /></Td>
                <Td>{s.active_rule_version ? `v${s.active_rule_version} live` : <span className="text-muted">None live</span>}</Td>
                <Td>{formatDate(s.last_verified_at)}</Td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={20} total={list.data!.total} onPage={setPage} />
        </>
      )}
    </div>
  );
}

/* ---------------- Scheme form ---------------- */
interface SchemeForm {
  scheme_code: string; name: string; department: string; government_level: string; state_scope: string; category: string;
  summary: string; eligibility_summary: string; required_documents: string; application_steps: string; official_url: string;
  benefits: Benefit[]; is_demo: boolean;
}
const BLANK: SchemeForm = { scheme_code: "", name: "", department: "", government_level: "STATE", state_scope: "MP", category: "EDUCATION",
  summary: "", eligibility_summary: "", required_documents: "", application_steps: "", official_url: "", benefits: [], is_demo: false };

const lines = (s: string) => s.split("\n").map((x) => x.trim()).filter(Boolean);

export function SchemeEditPage() {
  const { id } = useParams();
  const isNew = !id || id === "new";
  const nav = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const { vocab } = useVocab();
  const detail = useAsync(() => (isNew ? Promise.resolve(null) : admin.scheme(id!)), [id]);
  const [f, setF] = useState<SchemeForm>(BLANK);
  const save = useAction(async (body: unknown) => (isNew ? admin.createScheme(body) : admin.updateScheme(id!, body)));
  const isAdmin = user?.role === "ADMIN";

  useEffect(() => {
    const s = detail.data;
    if (!s) return;
    setF({ scheme_code: s.scheme_code, name: s.name, department: s.department, government_level: s.government_level,
      state_scope: s.state_scope.join(", "), category: s.category, summary: s.summary, eligibility_summary: s.eligibility_summary,
      required_documents: s.required_documents.join("\n"), application_steps: s.application_steps.join("\n"),
      official_url: s.official_url ?? "", benefits: s.benefits, is_demo: s.is_demo });
  }, [detail.data]);

  if (detail.loading) return <PageLoading />;
  if (detail.error) return <ErrorState message={detail.error.message} onRetry={detail.reload} />;
  const s = detail.data;
  const fe = save.error?.fieldErrors() ?? {};
  const set = (k: keyof SchemeForm) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  function body(extra: Record<string, unknown> = {}) {
    const scope = f.state_scope.toUpperCase().split(/[\s,]+/).filter(Boolean);
    const b: Record<string, unknown> = {
      name: f.name, department: f.department, government_level: f.government_level, state_scope: scope.length ? scope : ["ALL"],
      category: f.category, summary: f.summary, eligibility_summary: f.eligibility_summary,
      required_documents: lines(f.required_documents), application_steps: lines(f.application_steps),
      official_url: f.official_url || null, benefits: f.benefits.filter((x) => x.title.trim()), is_demo: f.is_demo, ...extra,
    };
    if (isNew) b.scheme_code = f.scheme_code.toUpperCase();
    return b;
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await save.run(body());
    if (r) { toast(isNew ? "Scheme created as a draft." : "Scheme saved."); if (isNew) nav(`/admin/schemes/${r.id}`); else detail.reload(); }
  }
  async function transition(extra: Record<string, unknown>, message: string) {
    const r = await save.run(extra);
    if (r) { toast(message); detail.reload(); }
  }

  return (
    <div className="max-w-4xl">
      <PageHeader title={isNew ? "Add scheme" : s!.name}
        description={isNew ? "New schemes start as drafts. Verify every fact against the official source (spec checklist) before activating." :
          <span className="flex flex-wrap items-center gap-2"><StateTag value={s!.status} /> Last verified {formatDate(s!.last_verified_at)}</span>}
        actions={!isNew && isAdmin && <>
          <Button variant="secondary" loading={save.pending} onClick={() => transition({ mark_verified: true }, "Marked as verified today.")}>Mark verified today</Button>
          {s!.status !== "ACTIVE" && <Button loading={save.pending} onClick={() => transition({ status: "ACTIVE" }, "Scheme published.")}>Publish</Button>}
          {s!.status === "ACTIVE" && <Button variant="secondary" loading={save.pending} onClick={() => transition({ status: "ARCHIVED" }, "Scheme archived.")}>Archive</Button>}
        </>} />
      {save.error && <div className="mb-4"><ErrorState message={save.error.details.length ? "Some fields need correcting." : save.error.message} /></div>}

      <form onSubmit={submit} className="space-y-6">
        <Card className="grid gap-4 sm:grid-cols-2">
          <Input label="Scheme code" value={f.scheme_code} onChange={set("scheme_code")} disabled={!isNew} required error={fe.scheme_code}
            hint="Stable internal code, e.g. MP_STUDENT_SUPPORT. Cannot be changed later." />
          <Input label="Official scheme name" value={f.name} onChange={set("name")} required error={fe.name} />
          <Input label="Issuing department" value={f.department} onChange={set("department")} required error={fe.department} />
          <Select label="Government level" value={f.government_level} onChange={set("government_level")} options={{ CENTRAL: "Central", STATE: "State" }} />
          <Input label="States covered" value={f.state_scope} onChange={set("state_scope")} error={fe.state_scope} hint="ALL, or state codes separated by commas (e.g. MP, RJ)." />
          <Select label="Category" value={f.category} onChange={set("category")} options={vocab?.categories ?? {}} error={fe.category} />
          <div className="sm:col-span-2"><Input label="Official application URL" type="url" value={f.official_url} onChange={set("official_url")} error={fe.official_url} hint="Only a verified government URL." /></div>
          <div className="sm:col-span-2"><Checkbox checked={f.is_demo} onChange={(e) => setF({ ...f, is_demo: e.target.checked })}
            label="This is demo or test data" description="Shown to citizens with a Demo data label. Never tick this for a real scheme, and never use demo data for a real scheme." /></div>
        </Card>
        <Card className="space-y-4">
          <Textarea label="Plain-language summary" rows={3} value={f.summary} onChange={set("summary")} error={fe.summary} />
          <Textarea label="Who may qualify (summary)" rows={4} value={f.eligibility_summary} onChange={set("eligibility_summary")} hint="The detailed, machine-checked conditions are managed as rules below." />
          <Textarea label="Required documents" rows={4} value={f.required_documents} onChange={set("required_documents")} hint="One document per line, as listed in the official source." />
          <Textarea label="How to apply" rows={4} value={f.application_steps} onChange={set("application_steps")} hint="One step per line, in order." />
        </Card>
        <Card className="space-y-3">
          <div className="flex items-center justify-between"><h2 className="text-lg">Benefits</h2>
            <Button type="button" variant="secondary" size="sm" onClick={() => setF({ ...f, benefits: [...f.benefits, { title: "", amount: null, conditions: null, source_ref: null }] })}>Add benefit</Button></div>
          {f.benefits.length === 0 && <p className="text-sm text-muted">No benefits added. Add only benefits confirmed in a current official source.</p>}
          {f.benefits.map((b, i) => {
            const upd = (patch: Partial<Benefit>) => setF({ ...f, benefits: f.benefits.map((x, j) => (j === i ? { ...x, ...patch } : x)) });
            return (
              <div key={i} className="grid gap-3 rounded-control border border-line p-3 sm:grid-cols-[2fr_1fr_1fr_auto]">
                <Input label="Benefit" value={b.title} onChange={(e) => upd({ title: e.target.value })} />
                <Input label="Amount (if verified)" value={b.amount ?? ""} onChange={(e) => upd({ amount: e.target.value || null })} />
                <Input label="Source page" value={b.source_ref ?? ""} onChange={(e) => upd({ source_ref: e.target.value || null })} placeholder="e.g. p4" />
                <div className="flex items-end"><Button type="button" variant="ghost" onClick={() => setF({ ...f, benefits: f.benefits.filter((_, j) => j !== i) })}>Remove</Button></div>
                <div className="sm:col-span-4"><Input label="Conditions" value={b.conditions ?? ""} onChange={(e) => upd({ conditions: e.target.value || null })} /></div>
              </div>
            );
          })}
        </Card>
        {isAdmin && <Button type="submit" size="lg" loading={save.pending}>{isNew ? "Create draft scheme" : "Save changes"}</Button>}
      </form>

      {!isNew && <RulesPanel schemeId={id!} rules={s!.rules} onChange={detail.reload} />}
    </div>
  );
}

/* ---------------- Rules ---------------- */
const RULE_TEMPLATE = JSON.stringify({ logic: "AND", conditions: [
  { id: "age_min", field: "age_years", operator: "GTE", value: 18, source_ref: "doc-version:p1" },
] }, null, 2);
const TEST_PROFILES = JSON.stringify([
  { date_of_birth: "2000-01-01", state_code: "MP", annual_family_income_band: "100000_200000" },
  { date_of_birth: "2010-01-01", state_code: "MP" },
], null, 2);

function RulesPanel({ schemeId, rules, onChange }: { schemeId: string; rules: Rule[]; onChange: () => void }) {
  const { user } = useAuth();
  const toast = useToast();
  const latest = rules[0];
  const editable = latest && ["DRAFT", "PENDING_REVIEW"].includes(latest.status) ? latest : null;
  const [text, setText] = useState(JSON.stringify((editable ?? latest)?.rule_json ?? JSON.parse(RULE_TEMPLATE), null, 2));
  const [profilesText, setProfilesText] = useState(TEST_PROFILES);
  const [results, setResults] = useState<{ status: string; summary: string; conditions: { id: string; outcome: string; requirement: string }[] }[] | null>(null);
  const [jsonError, setJsonError] = useState<string | null>(null);
  const [effective, setEffective] = useState("");
  const act = useAction(async (fn: () => Promise<unknown>, message: string) => { await fn(); toast(message); onChange(); return true; });

  function parsed() {
    const r = parseJson(text);
    setJsonError(r.error);
    return r.error ? null : r.value;
  }
  async function test() {
    const rule = parsed();
    const prof = parseJson(profilesText);
    if (!rule || prof.error) { if (prof.error) setJsonError(prof.error); return; }
    try { setResults((await admin.testRule(rule, prof.value as unknown[])).results); }
    catch (e) { setJsonError(e instanceof ApiError ? [e.message, ...e.details.map((d) => `${d.field}: ${d.issue}`)].join(" ") : String(e)); }
  }
  const ruleErrors = act.error?.details.map((d) => `${d.field}: ${d.issue}`).join("; ");

  return (
    <section className="mt-10 space-y-4">
      <h2 className="text-2xl">Eligibility rules</h2>
      <Notice>Rules are checked by the deterministic engine. A rule goes live only after it is submitted, approved by an admin and published.
        Publishing creates a new version and re-checks affected citizens; old versions are kept.</Notice>
      {rules.length > 0 && (
        <Table head={["Version", "Status", "Effective from", "Notes"]}>
          {rules.map((r) => (
            <tr key={r.id}><Td>v{r.version}</Td><Td><StateTag value={r.status} /></Td><Td>{formatDate(r.effective_from, true)}</Td><Td className="max-w-md whitespace-pre-line text-muted">{r.notes}</Td></tr>
          ))}
        </Table>
      )}
      <Card className="space-y-4">
        <div className="grid gap-4 lg:grid-cols-2">
          <JsonEditor label={editable ? `Rule v${editable.version} (${editable.status === "DRAFT" ? "draft" : "waiting for review"})` : "New rule version"}
            value={text} onChange={setText} error={jsonError ?? ruleErrors} />
          <JsonEditor label="Test profiles" value={profilesText} onChange={setProfilesText} />
        </div>
        <p className="text-sm text-muted">Fields: age_years, annual_family_income, state_code, district_code, location_type, occupation_code, education_level,
          social_category, disability_status, gender, landholding_band, farmer_type. Operators: EQ, NEQ, GT, GTE, LT, LTE, IN, NOT_IN, BETWEEN, EXISTS.
          Groups use "logic": "AND" or "OR" (up to 4 levels).</p>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={test}>Test against profiles</Button>
          {editable ? (
            <>
              {editable.status === "DRAFT" && <Button variant="secondary" loading={act.pending} onClick={() => { const r = parsed(); if (r) void act.run(() => admin.editRule(editable.id, r), "Draft saved."); }}>Save draft</Button>}
              {editable.status === "DRAFT" && <Button loading={act.pending} onClick={() => act.run(() => admin.submitRule(editable.id), "Submitted for review.")}>Submit for review</Button>}
              {editable.status === "PENDING_REVIEW" && user?.role === "ADMIN" && <>
                <Button loading={act.pending} onClick={() => act.run(() => admin.reviewRule(editable.id, "APPROVE"), "Rule approved.")}>Approve</Button>
                <Button variant="secondary" loading={act.pending} onClick={() => act.run(() => admin.reviewRule(editable.id, "REJECT", "Rejected in rule editor"), "Rule rejected.")}>Reject</Button>
              </>}
            </>
          ) : (
            <Button loading={act.pending} onClick={() => { const r = parsed(); if (r) void act.run(() => admin.createRule(schemeId, r), "New draft rule created."); }}>Create draft rule</Button>
          )}
        </div>
        {latest?.status === "APPROVED" && user?.role === "ADMIN" && (
          <div className="flex flex-wrap items-end gap-3 rounded-card bg-accent-soft p-4">
            <Input label="Effective from (leave empty for now)" type="datetime-local" value={effective} onChange={(e) => setEffective(e.target.value)} />
            <Button loading={act.pending} onClick={() => act.run(() => admin.publishRule(latest.id, effective ? new Date(effective).toISOString() : undefined), "Rule published. Affected citizens are being re-checked.")}>
              Publish rule v{latest.version}
            </Button>
          </div>
        )}
        {results && (
          <ul className="space-y-3">
            {results.map((r, i) => (
              <li key={i} className="rounded-control border border-line p-3">
                <div className="flex items-center gap-2"><span className="text-sm text-muted">Profile {i + 1}</span><StatusBadge status={r.status as AssessmentStatus} /></div>
                <p className="mt-1 text-sm">{r.summary}</p>
                <ul className="mt-2 flex flex-wrap gap-3">{r.conditions.map((c) => (
                  <li key={c.id} className="flex items-center gap-1.5 text-sm"><Stamp outcome={c.outcome as "PASS"} />{c.requirement}</li>
                ))}</ul>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </section>
  );
}

/* ---------------- Rule review queue ---------------- */
export function RuleReviewsPage() {
  const list = useAsync(() => admin.rules("PENDING_REVIEW").then((r) => r.items), []);
  return (
    <div>
      <PageHeader title="Rule reviews" description="Rules waiting for an admin decision." />
      {list.error ? <ErrorState message={list.error.message} onRetry={list.reload} /> : list.loading ? <PageLoading /> :
        list.data!.length === 0 ? <EmptyState title="No rules are waiting for review" /> : (
          <Table head={["Scheme", "Version", "Submitted", ""]}>
            {list.data!.map((r) => (
              <tr key={r.id}><Td>{r.scheme_name ?? r.scheme_id}</Td><Td>v{r.version}</Td><Td>{formatDate(r.created_at, true)}</Td>
                <Td><LinkButton to={`/admin/schemes/${r.scheme_id}`} size="sm" variant="secondary">Review</LinkButton></Td></tr>
            ))}
          </Table>
        )}
    </div>
  );
}
