import { useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";

import { useAuth, useToast, useVocab } from "@/app/providers";
import { Button, Card, EmptyState, ErrorState, Input, Notice, PageHeader, PageLoading, Pagination, Select, Textarea } from "@/components/ui";
import { StateTag, Table, Td } from "@/features/admin/shared";
import { useAction, useAsync } from "@/hooks/useAsync";
import { admin } from "@/services/endpoints";
import type { DocumentRecord } from "@/types/api";
import { bytes, formatDate } from "@/utils/format";

const RUNNING = ["QUEUED", "PROCESSING"];

function UploadForm({ onDone, existing }: { onDone: () => void; existing: DocumentRecord[] }) {
  const toast = useToast();
  const { status } = useVocab();
  const schemes = useAsync(() => admin.schemes({ page: 1 }), []);
  const [file, setFile] = useState<File | null>(null);
  const [f, setF] = useState({ document_id: "", title: "", issuer: "", scheme_id: "", version_label: "v1", publication_date: "", effective_date: "", source_url: "" });
  const [fileError, setFileError] = useState<string | null>(null);
  const up = useAction(admin.upload);
  const max = status?.max_upload_mb ?? 20;
  const fe = up.error?.fieldErrors() ?? {};

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file) { setFileError("Choose a PDF file."); return; }
    if (!file.name.toLowerCase().endsWith(".pdf")) { setFileError("Only PDF files are accepted."); return; }
    if (file.size > max * 1024 * 1024) { setFileError(`The file is larger than ${max} MB.`); return; }
    const form = new FormData();
    form.append("file", file);
    Object.entries(f).forEach(([k, v]) => { if (v && (k !== "title" && k !== "issuer" && k !== "scheme_id" || !f.document_id)) form.append(k, v); });
    const r = await up.run(form);
    if (r) { toast("Uploaded. Processing has started."); setFile(null); setF({ ...f, title: "", issuer: "", document_id: "", version_label: "v1" }); onDone(); }
  }
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <Card>
      <h2 className="text-lg">Upload an official document</h2>
      <form onSubmit={submit} className="mt-4 grid gap-4 sm:grid-cols-2" noValidate>
        <div className="sm:col-span-2">
          <label className="text-sm font-semibold">PDF file (max {max} MB)
            <input type="file" accept="application/pdf,.pdf" className="mt-1.5 block w-full text-sm file:mr-3 file:rounded-control file:border-0 file:bg-ink file:px-3 file:py-2 file:font-semibold file:text-white"
              onChange={(e) => { setFile(e.target.files?.[0] ?? null); setFileError(null); }} />
          </label>
          {(fileError || fe.file) && <p className="mt-1 text-sm font-medium text-danger">{fileError || fe.file}</p>}
        </div>
        <Select label="Is this a new version of an existing document?" value={f.document_id} onChange={set("document_id")}
          placeholder="No, it is a new document" options={existing.map((d) => [d.id, d.title] as [string, string])} />
        <Input label="Version label" value={f.version_label} onChange={set("version_label")} required hint="As printed on the document, e.g. 2026 revision." />
        {!f.document_id && <>
          <Input label="Document title" value={f.title} onChange={set("title")} required error={fe.title} />
          <Input label="Issuing authority" value={f.issuer} onChange={set("issuer")} required error={fe.issuer} />
          <Select label="Scheme" value={f.scheme_id} onChange={set("scheme_id")} placeholder="Not linked to a scheme"
            options={(schemes.data?.items ?? []).map((s) => [s.id, s.name] as [string, string])} />
        </>}
        <Input label="Official source URL" type="url" value={f.source_url} onChange={set("source_url")} hint="Where the file was downloaded from." />
        <Input label="Publication date" type="date" value={f.publication_date} onChange={set("publication_date")} />
        <Input label="Effective date" type="date" value={f.effective_date} onChange={set("effective_date")} />
        {up.error && !up.error.details.length && <div className="sm:col-span-2"><ErrorState message={up.error.message} /></div>}
        <div className="sm:col-span-2"><Button type="submit" loading={up.pending}>Upload and process</Button></div>
      </form>
    </Card>
  );
}

export function DocumentsPage() {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const list = useAsync(() => admin.documents({ q, page }), [q, page]);
  const anyRunning = list.data?.items.some((d) => d.versions.some((v) => RUNNING.includes(v.extraction_status)));

  useEffect(() => { // poll while something is processing
    if (!anyRunning) return;
    const t = setInterval(list.reload, 3000);
    return () => clearInterval(t);
  }, [anyRunning, list.reload]);

  return (
    <div className="space-y-6">
      <PageHeader title="Document library" description="Uploaded files are kept unchanged. Only approved versions are used for citizen answers." />
      <UploadForm onDone={list.reload} existing={list.data?.items ?? []} />
      <div className="max-w-sm"><Input label="Search documents" type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} /></div>
      {list.error ? <ErrorState message={list.error.message} onRetry={list.reload} /> : list.loading && !list.data ? <PageLoading /> :
        list.data!.items.length === 0 ? <EmptyState title="No documents yet">Upload an official PDF to start building the knowledge base.</EmptyState> : (
          <>
            <Table head={["Document", "Version", "Status", "Step / problem", "Uploaded", ""]}>
              {list.data!.items.flatMap((d) => d.versions.map((v, i) => (
                <tr key={v.id} className={i > 0 ? "bg-paper/50" : ""}>
                  <Td>{i === 0 ? <><p className="font-semibold">{d.title}</p><p className="text-muted">{d.issuer}{d.scheme_name && `, for ${d.scheme_name}`}</p></> : <span className="text-muted">earlier version</span>}</Td>
                  <Td>{v.version_label}<div className="text-xs text-muted">{bytes(v.size_bytes)}{v.page_count ? `, ${v.page_count} pages` : ""}</div></Td>
                  <Td><StateTag value={v.status} />{d.current_version_id === v.id && <div className="mt-1 text-xs text-match">Current</div>}</Td>
                  <Td className="max-w-xs text-muted">{RUNNING.includes(v.extraction_status) ? (v.job?.current_step ?? "Waiting") : v.job?.error_message ?? (v.warnings.length ? `${v.warnings.length} warning(s)` : "")}</Td>
                  <Td>{formatDate(v.created_at, true)}</Td>
                  <Td><Link to={`/admin/document-versions/${v.id}`} className="font-semibold text-ink underline">Open</Link></Td>
                </tr>
              )))}
            </Table>
            <Pagination page={page} pageSize={20} total={list.data!.total} onPage={setPage} />
          </>
        )}
    </div>
  );
}

export function VersionReviewPage() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const toast = useToast();
  const v = useAsync(() => admin.version(id), [id]);
  const [notes, setNotes] = useState("");
  const [page, setPage] = useState(1);
  const act = useAction(async (fn: () => Promise<unknown>, msg: string) => { await fn(); toast(msg); v.reload(); return true; });
  const running = v.data && RUNNING.includes(v.data.extraction_status);
  useEffect(() => { if (!running) return; const t = setInterval(v.reload, 3000); return () => clearInterval(t); }, [running, v.reload]);

  if (v.loading && !v.data) return <PageLoading />;
  if (v.error) return <ErrorState message={v.error.message} onRetry={v.reload} />;
  const d = v.data!;
  const pages = d.pages ?? [];
  const current = pages.find((p) => p.page === page);
  const sug = d.suggested_fields;
  const canReview = d.extraction_status === "NEEDS_REVIEW" && d.approval_status === "PENDING" && user?.role === "ADMIN";

  return (
    <div className="space-y-6">
      <Link to="/admin/documents" className="text-sm text-muted underline">Document library</Link>
      <PageHeader title={`${d.document?.title} (${d.version_label})`}
        description={<span className="flex flex-wrap items-center gap-2"><StateTag value={d.status} /> {d.original_filename}, SHA-256 {d.checksum.slice(0, 12)}…</span>}
        actions={(d.extraction_status === "FAILED" || (d.extraction_status === "NEEDS_REVIEW" && d.approval_status === "PENDING")) &&
          <Button variant="secondary" loading={act.pending} onClick={() => act.run(() => admin.reprocess(d.id), "Reprocessing started.")}>Reprocess</Button>} />
      {act.error && <ErrorState message={act.error.message} />}
      {running && <Notice>Processing: {d.job?.current_step ?? "queued"}. This page refreshes automatically.</Notice>}
      {d.extraction_status === "FAILED" && <ErrorState message={`Processing failed${d.job?.current_step ? ` at ${d.job.current_step}` : ""}: ${d.job?.error_message ?? "see warnings"}`} />}
      {d.warnings.length > 0 && <Notice tone="accent"><ul className="list-disc space-y-1 pl-5">{d.warnings.map((w) => <li key={w}>{w}</li>)}</ul></Notice>}

      {pages.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
          <Card>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg">Extracted text</h2>
              <div className="flex items-center gap-2">
                <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous page</Button>
                <span className="text-sm">Page {page} of {pages.length}</span>
                <Button size="sm" variant="secondary" disabled={page >= pages.length} onClick={() => setPage(page + 1)}>Next page</Button>
              </div>
            </div>
            {current?.ocr && <p className="mb-2 text-sm font-semibold text-info">This page was read with OCR. Check numbers carefully.</p>}
            <pre className="max-h-[60vh] overflow-auto whitespace-pre-wrap rounded-control bg-paper p-4 font-sans text-sm">{current?.text || "(no text on this page)"}</pre>
          </Card>
          <Card className="space-y-4">
            <h2 className="text-lg">Suggested fields</h2>
            <p className="text-sm text-muted">{sug?.note}</p>
            {sug && Object.entries(sug.sections).map(([k, sec]) => (
              <div key={k}>
                <h3 className="text-sm font-bold capitalize">{k.replace(/_/g, " ")} <button className="font-normal underline" onClick={() => setPage(sec.page)}>page {sec.page}</button></h3>
                <p className="mt-1 whitespace-pre-line text-sm">{sec.text || "(heading only)"}</p>
              </div>
            ))}
            {sug && (["amounts", "ages", "urls"] as const).map((k) => sug.found[k].length > 0 && (
              <div key={k}><h3 className="text-sm font-bold capitalize">{k} found</h3>
                <ul className="text-sm">{sug.found[k].map((x, i) => <li key={i}>{x.value} <button className="text-muted underline" onClick={() => setPage(x.page)}>p{x.page}</button></li>)}</ul></div>
            ))}
            {d.document?.scheme_id && <Link className="text-sm font-semibold text-ink underline" to={`/admin/schemes/${d.document.scheme_id}`}>Copy verified facts into the scheme record</Link>}
          </Card>
        </div>
      )}

      {canReview && (
        <Card className="space-y-3">
          <h2 className="text-lg">Review this version</h2>
          <p className="text-sm text-muted">Approving makes this the current version used for citizen answers. The previous version is archived, not deleted.
            Detected policy changes are reviewed separately under Policy changes.</p>
          <Textarea label="Review notes" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} hint="Required when rejecting." />
          <div className="flex gap-2">
            <Button loading={act.pending} onClick={() => act.run(() => admin.reviewVersion(d.id, "APPROVE", notes || undefined), "Version approved and now current.")}>Approve version</Button>
            <Button variant="secondary" loading={act.pending} disabled={!notes.trim()} onClick={() => act.run(() => admin.reviewVersion(d.id, "REJECT", notes), "Version rejected.")}>Reject version</Button>
          </div>
        </Card>
      )}
      {d.review_notes && <Notice>Review notes: {d.review_notes}</Notice>}
    </div>
  );
}
