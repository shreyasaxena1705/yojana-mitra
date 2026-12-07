import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { useAuth, useToast } from "@/app/providers";
import { Button, Card, EmptyState, ErrorState, Input, Notice, PageHeader, PageLoading, Pagination, Select, Textarea } from "@/components/ui";
import { JsonEditor, parseJson, StateTag, Table, Td } from "@/features/admin/shared";
import { useAction, useAsync } from "@/hooks/useAsync";
import { admin } from "@/services/endpoints";
import { formatDate, sentenceCase } from "@/utils/format";

export function PolicyChangesPage() {
  const [status, setStatus] = useState("PENDING_REVIEW");
  const [page, setPage] = useState(1);
  const list = useAsync(() => admin.changes({ status, page }), [status, page]);
  return (
    <div>
      <PageHeader title="Policy changes" description="Differences found between a new document version and the current approved one. Nothing changes for citizens until a change is approved and published." />
      <div className="mb-4 max-w-xs">
        <Select label="Show" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} placeholder="All changes"
          options={{ PENDING_REVIEW: "Waiting for review", APPROVED: "Approved, not published", ACTIVE: "Published", SCHEDULED: "Scheduled", REJECTED: "Rejected" }} />
      </div>
      {list.error ? <ErrorState message={list.error.message} onRetry={list.reload} /> : list.loading && !list.data ? <PageLoading /> :
        list.data!.items.length === 0 ? <EmptyState title="No changes in this group" /> : (
          <>
            <Table head={["Change", "Scheme", "Impact", "Status", "Found"]}>
              {list.data!.items.map((c) => (
                <tr key={c.id}>
                  <Td><Link to={`/admin/policy-changes/${c.id}`} className="font-semibold text-ink hover:underline">{c.summary}</Link></Td>
                  <Td>{c.scheme_name ?? "—"}</Td><Td><StateTag value={c.impact_level} /></Td><Td><StateTag value={c.review_status} /></Td>
                  <Td>{formatDate(c.created_at)}</Td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={20} total={list.data!.total} onPage={setPage} />
          </>
        )}
    </div>
  );
}

export function PolicyChangeDetailPage() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const toast = useToast();
  const c = useAsync(() => admin.change(id), [id]);
  const [notes, setNotes] = useState("");
  const [ruleText, setRuleText] = useState("");
  const [effective, setEffective] = useState("");
  const [jsonErr, setJsonErr] = useState<string | null>(null);
  const act = useAction(async (fn: () => Promise<unknown>, msg: string) => { await fn(); toast(msg); c.reload(); return true; });

  useEffect(() => {
    const rule = c.data?.proposed_rule_change?.rule_json;
    setRuleText(rule ? JSON.stringify(rule, null, 2) : "");
  }, [c.data]);

  if (c.loading && !c.data) return <PageLoading />;
  if (c.error) return <ErrorState message={c.error.message} onRetry={c.reload} />;
  const d = c.data!;
  const pending = d.review_status === "PENDING_REVIEW";
  const highImpact = d.impact_level === "HIGH" || d.impact_level === "UNKNOWN";
  const canApprove = pending && (!highImpact || user?.role === "ADMIN");

  function approve() {
    let rule_json: unknown;
    if (ruleText.trim()) {
      const r = parseJson(ruleText);
      if (r.error) { setJsonErr(r.error); return; }
      rule_json = r.value;
    }
    setJsonErr(null);
    void act.run(() => admin.reviewChange(d.id, { decision: "APPROVE", notes: notes || undefined, rule_json,
      effective_from: effective ? new Date(effective).toISOString() : null }), "Change approved. Publish it to make it live.");
  }

  return (
    <div className="space-y-6">
      <Link to="/admin/policy-changes" className="text-sm text-muted underline">Policy changes</Link>
      <PageHeader title={d.summary} description={<span className="flex flex-wrap items-center gap-2">
        <StateTag value={d.review_status} /><StateTag value={d.impact_level} /> {sentenceCase(d.change_category)} change{d.scheme_name && ` in ${d.scheme_name}`}</span>} />
      {act.error && <ErrorState message={[act.error.message, ...act.error.details.map((x) => `${x.field}: ${x.issue}`)].join(" ")} />}

      <div className="grid gap-4 md:grid-cols-2">
        {([["Before", d.old_text, d.old_source_ref, d.old_version], ["After", d.new_text, d.new_source_ref, d.new_version]] as const).map(([title, text, ref, ver]) => (
          <Card key={title} className={title === "After" ? "border-accent/60" : ""}>
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-lg">{title}</h2>
              <span className="text-sm text-muted">{ver ? `Version ${ver.version_label}` : "—"}{ref && `, ${ref}`}</span>
            </div>
            {ver && <Link to={`/admin/document-versions/${ver.id}`} className="text-sm underline">Open document version ({ver.approval_status.toLowerCase()})</Link>}
            <p className="mt-3 whitespace-pre-line">{text ?? <em className="text-muted">Not present in this version</em>}</p>
          </Card>
        ))}
      </div>

      {d.proposed_rule_change?.edits && (
        <Card>
          <h2 className="text-lg">Suggested rule edit</h2>
          <p className="text-sm text-muted">{d.proposed_rule_change.note}</p>
          <ul className="mt-2 text-sm">{d.proposed_rule_change.edits.map((e) => (
            <li key={e.condition_id}><strong>{e.field}</strong> ({e.condition_id}): {JSON.stringify(e.old_value)} → {JSON.stringify(e.new_value)}</li>
          ))}</ul>
        </Card>
      )}
      {d.active_rule && (
        <details className="rounded-card border border-line bg-surface p-4"><summary className="cursor-pointer font-semibold">Current live rule (v{d.active_rule.version})</summary>
          <pre className="mt-3 overflow-auto text-xs">{JSON.stringify(d.active_rule.rule_json, null, 2)}</pre></details>
      )}

      {pending && (
        <Card className="space-y-4">
          <h2 className="text-lg">Your decision</h2>
          {highImpact && <Notice tone="accent">High-impact change: it may change who qualifies. Compare both passages with the original documents before approving. Notes are required.</Notice>}
          {d.scheme_id && <JsonEditor label="Rule to publish if approved (optional, editable)" value={ruleText} onChange={setRuleText} error={jsonErr} rows={12} />}
          <Textarea label="Review notes" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} hint="Say what you checked. Required to reject, and to approve a high-impact change." />
          <Input label="Effective from (optional)" type="datetime-local" value={effective} onChange={(e) => setEffective(e.target.value)} />
          <div className="flex flex-wrap gap-2">
            <Button onClick={approve} loading={act.pending} disabled={!canApprove || (highImpact && !notes.trim())}>Approve change</Button>
            <Button variant="secondary" loading={act.pending} disabled={!notes.trim()} onClick={() => act.run(() => admin.reviewChange(d.id, { decision: "REJECT", notes }), "Change rejected. Live rules are unchanged.")}>Reject change</Button>
          </div>
          {!canApprove && <p className="text-sm text-muted">Only an administrator can approve high-impact changes.</p>}
        </Card>
      )}
      {d.review_status === "APPROVED" && (
        <Card className="space-y-3">
          <h2 className="text-lg">Publish</h2>
          <p className="text-sm text-muted">Publishing {d.proposed_rule_change?.rule_json ? "creates a new rule version and re-checks affected citizens" : "marks the scheme as updated"}.
            The new document version must be approved first ({d.new_version?.approval_status.toLowerCase()}).</p>
          {user?.role === "ADMIN"
            ? <Button loading={act.pending} onClick={() => act.run(() => admin.publishChange(d.id), "Published.")}>Publish change</Button>
            : <p className="text-sm">An administrator must publish this change.</p>}
        </Card>
      )}
      {(d.review_notes || d.published_at) && (
        <Notice>
          {d.review_notes && <p>Review notes: {d.review_notes} ({formatDate(d.reviewed_at, true)})</p>}
          {d.published_at && <p>Published {formatDate(d.published_at, true)}.{d.reassessment_status && ` Re-check of citizens: ${sentenceCase(d.reassessment_status)}.`}</p>}
        </Notice>
      )}
    </div>
  );
}

export function AuditPage() {
  const [filters, setFilters] = useState({ action: "", target_type: "", date_from: "", date_to: "" });
  const [page, setPage] = useState(1);
  const list = useAsync(() => admin.audit({ ...filters, page, page_size: 50 }), [JSON.stringify(filters), page]);
  const set = (k: keyof typeof filters) => (e: { target: { value: string } }) => { setFilters({ ...filters, [k]: e.target.value }); setPage(1); };
  return (
    <div>
      <PageHeader title="Audit log" description="A read-only record of important actions. Entries cannot be edited or deleted from the app." />
      <div className="mb-4 grid gap-3 sm:grid-cols-4">
        <Select label="Action" value={filters.action} onChange={set("action")} placeholder="All actions" options={(list.data?.actions ?? []).map((a) => [a, sentenceCase(a)] as [string, string])} />
        <Select label="Target" value={filters.target_type} onChange={set("target_type")} placeholder="All targets"
          options={["scheme", "scheme_rule", "document", "document_version", "policy_change", "user", "user_profile"].map((t) => [t, sentenceCase(t)] as [string, string])} />
        <Input label="From" type="date" value={filters.date_from} onChange={set("date_from")} />
        <Input label="To" type="date" value={filters.date_to} onChange={set("date_to")} />
      </div>
      {list.error ? <ErrorState message={list.error.message} onRetry={list.reload} /> : list.loading && !list.data ? <PageLoading /> : (
        <>
          <Table head={["When", "Who", "Action", "Target", "Details"]} empty={list.data!.items.length === 0 && <p className="p-6 text-center text-muted">No matching entries.</p>}>
            {list.data!.items.map((a) => (
              <tr key={a.id}>
                <Td className="whitespace-nowrap">{formatDate(a.created_at, true)}</Td><Td>{a.actor_email ?? "System"}</Td>
                <Td>{sentenceCase(a.action)}</Td><Td className="text-muted">{a.target_type} {a.target_id?.slice(0, 8)}</Td>
                <Td className="max-w-sm break-words text-xs text-muted">{Object.keys(a.metadata).length ? JSON.stringify(a.metadata) : ""}</Td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={50} total={list.data!.total} onPage={setPage} />
        </>
      )}
    </div>
  );
}

export function UsersPage() {
  const { user: currentUser } = useAuth();
  const toast = useToast();
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const list = useAsync(() => admin.users({ q, page }), [q, page]);
  async function setRole(id: string, role: string) {
    try { await admin.setRole(id, role); toast("Role updated."); list.reload(); } catch (e) { toast((e as Error).message, "error"); }
  }
  return (
    <div>
      <PageHeader title="Users" description="Change roles only when needed. Every change is recorded in the audit log." />
      <div className="mb-4 max-w-sm"><Input label="Search by name or email" type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} /></div>
      {list.error ? <ErrorState message={list.error.message} onRetry={list.reload} /> : list.loading && !list.data ? <PageLoading /> : (
        <>
          <Table head={["User", "Joined", "Status", "Role"]}>
            {list.data!.items.map((u) => (
              <tr key={u.id}>
                <Td><p className="font-semibold">{u.display_name}</p><p className="text-muted">{u.email}</p></Td>
                <Td>{formatDate(u.created_at)}</Td>
                <Td>{u.is_active ? <StateTag value="ACTIVE" /> : <StateTag value={u.deletion_requested_at ? "DELETION_REQUESTED" : "INACTIVE"} />}</Td>
                <Td>
                  <label className="sr-only" htmlFor={`role-${u.id}`}>Role for {u.email}</label>
                  <select id={`role-${u.id}`} value={u.role} disabled={u.id === currentUser?.id} onChange={(e) => setRole(u.id, e.target.value)}
                    className="h-9 rounded-control border border-line bg-surface px-2">
                    <option value="CITIZEN">Citizen</option><option value="CONTENT_MANAGER">Content manager</option><option value="ADMIN">Administrator</option>
                  </select>
                </Td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={20} total={list.data!.total} onPage={setPage} />
        </>
      )}
    </div>
  );
}
