import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { useLanguage, useToast, useVocab } from "@/app/providers";
import { Button, EmptyState, ErrorState, Notice, Spinner } from "@/components/ui";
import { useAsync } from "@/hooks/useAsync";
import { fmt } from "@/i18n";
import { chat } from "@/services/endpoints";
import type { ChatMessage, Citation } from "@/types/api";
import { cx, formatDate } from "@/utils/format";

function CitationList({ citations }: { citations: Citation[] }) {
  const { lang, t } = useLanguage();
  if (!citations.length) return null;
  return (
    <ol className="mt-3 space-y-2 border-t border-line pt-3 text-sm">
      {citations.map((c, i) => (
        <li key={`${c.document_version_id}-${c.page}-${i}`} className="flex gap-2">
          <span className="grid size-5 shrink-0 place-items-center rounded bg-ink text-xs font-bold text-white">{i + 1}</span>
          <div>
            <p className="font-semibold">
              {c.title}{c.page ? `, ${t.chat.pageWord} ${c.page}` : ""}{c.section ? ` (${c.section})` : ""}
            </p>
            <p className="text-muted">
              {c.issuer}
              {c.version_label && `, ${t.chat.versionWord} ${c.version_label}`}
              {c.publication_date && `, ${t.chat.publishedWord} ${formatDate(c.publication_date, false, lang)}`}
            </p>
            <blockquote className="mt-1 border-l-2 border-accent pl-2 text-muted">{c.quote}</blockquote>
            {c.url && <a className="text-ink underline" href={c.url} target="_blank" rel="noopener noreferrer">{t.chat.openOfficialDoc}</a>}
          </div>
        </li>
      ))}
    </ol>
  );
}

function Bubble({ m }: { m: ChatMessage }) {
  const [feedback, setFeedback] = useState(m.feedback);
  const { t } = useLanguage();
  const toast = useToast();
  if (m.role === "user") {
    return <div className="ml-auto max-w-[85%] rounded-card rounded-br-sm bg-ink px-4 py-2.5 text-white">{m.content}</div>;
  }
  async function send(f: "HELPFUL" | "NOT_HELPFUL") {
    try { await chat.feedback(m.message_id, f); setFeedback(f); toast(t.chat.feedbackToast); }
    catch (e) { toast((e as Error).message, "error"); }
  }
  return (
    <div className="max-w-[92%] rounded-card rounded-bl-sm border border-line bg-surface px-4 py-3">
      {m.message === "LLM_NOT_CONFIGURED" && <p className="mb-2 text-sm font-semibold text-info">{t.chat.llmNotConfiguredBubble}</p>}
      <p className="whitespace-pre-line">{m.content}</p>
      <CitationList citations={m.citations} />
      {m.grounded === false && m.message !== "LLM_NOT_CONFIGURED" && m.message !== "SENSITIVE_DATA_WARNING" && (
        <p className="mt-2 text-sm text-muted">{t.chat.noApprovedSource}</p>
      )}
      <div className="mt-2 flex gap-2 text-sm">
        <span className="text-muted">{t.chat.wasUseful}</span>
        {(["HELPFUL", "NOT_HELPFUL"] as const).map((f) => (
          <button key={f} onClick={() => send(f)} aria-pressed={feedback === f}
            className={cx("rounded px-1.5 font-semibold", feedback === f ? "bg-ink text-white" : "text-ink underline")}>
            {f === "HELPFUL" ? t.chat.yes : t.chat.no}
          </button>
        ))}
      </div>
    </div>
  );
}

export function ChatPage() {
  const { sessionId } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const { t } = useLanguage();
  const { status } = useVocab();
  const sessions = useAsync(() => chat.list(), []);
  const thread = useAsync(() => (sessionId ? chat.messages(sessionId) : Promise.resolve(null)), [sessionId]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => { setMessages(thread.data?.items ?? []); }, [thread.data]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages.length, sending]);

  async function newSession() {
    try { const s = await chat.create(null); sessions.reload(); nav(`/assistant/${s.id}`); }
    catch (e) { toast((e as Error).message, "error"); }
  }

  async function send(e?: FormEvent, preset?: string) {
    e?.preventDefault();
    const q = (preset ?? text).trim();
    if (q.length < 2 || sending) return;
    let sid = sessionId;
    const created = !sid;
    setSending(true);
    setSendError(null);
    try {
      if (!sid) { sid = (await chat.create(null)).id; nav(`/assistant/${sid}`, { replace: true }); }
      const optimistic: ChatMessage = { message_id: `local-${Date.now()}`, role: "user", content: q, answer: null, citations: [],
        grounded: null, message: null, feedback: null, created_at: new Date().toISOString() };
      setMessages((m) => [...m, optimistic]);
      setText("");
      const answer = await chat.ask(sid, q);
      setMessages((m) => [...m, answer]);
      sessions.reload();
      if (created) thread.reload(); // the new thread loaded mid-request; resync with the server copy
    } catch (err) {
      setSendError((err as Error).message);
      setText(q);
      setMessages((m) => m.filter((x) => !x.message_id.startsWith("local-") || x.content !== q));
    } finally { setSending(false); }
  }

  async function remove(id: string) {
    try { await chat.remove(id); sessions.reload(); if (id === sessionId) nav("/assistant"); toast(t.chat.deletedToast); }
    catch (e) { toast((e as Error).message, "error"); }
  }

  const session = thread.data?.session;
  return (
    <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
      <aside className="space-y-3">
        <Button className="w-full" onClick={newSession}>{t.chat.newConversation}</Button>
        <nav aria-label="Conversations" className="space-y-1">
          {sessions.loading && !sessions.data ? <Spinner small /> : sessions.data?.items.map((s) => (
            <div key={s.id} className={cx("group flex items-center rounded-control", s.id === sessionId ? "bg-ink/8" : "hover:bg-ink/5")}>
              <Link to={`/assistant/${s.id}`} className="min-w-0 flex-1 truncate px-3 py-2 text-sm font-medium">{s.title}</Link>
              <button onClick={() => remove(s.id)} aria-label={`Delete ${s.title}`} className="px-2 text-muted opacity-60 hover:text-danger group-hover:opacity-100">×</button>
            </div>
          ))}
        </nav>
      </aside>

      <section className="flex min-h-[70dvh] flex-col rounded-card border border-line bg-paper">
        <header className="border-b border-line bg-surface px-5 py-4 rounded-t-card">
          <h1 className="text-xl">{session?.title ?? t.chat.askAboutSchemes}</h1>
          <p className="text-sm text-muted">
            {fmt(t.chat.headerDesc, { scope: session?.scheme_id ? t.chat.forThisScheme : "" })}
            {session?.scheme_id && <> <Link to={`/schemes/${session.scheme_id}`} className="underline">{t.chat.openScheme}</Link></>}
          </p>
        </header>
        {status && !status.llm_configured && (
          <div className="px-5 pt-4"><Notice tone="accent">{t.chat.llmNotConfiguredNotice}</Notice></div>
        )}
        <div className="flex-1 space-y-4 overflow-y-auto px-5 py-5" aria-live="polite">
          {thread.error ? <ErrorState message={thread.error.message} onRetry={thread.reload} />
            : thread.loading && sessionId ? <Spinner /> : messages.length === 0 ? (
              <EmptyState title={t.chat.askAQuestion}>
                <div className="mt-3 flex flex-wrap justify-center gap-2">
                  {t.chat.suggestions.map((s) => <Button key={s} variant="secondary" size="sm" onClick={() => send(undefined, s)}>{s}</Button>)}
                </div>
              </EmptyState>
            ) : messages.map((m) => <Bubble key={m.message_id} m={m} />)}
          {sending && <div className="flex items-center gap-2 text-muted"><Spinner small /> {t.chat.searching}</div>}
          <div ref={endRef} />
        </div>
        <form onSubmit={send} className="border-t border-line bg-surface p-4 rounded-b-card">
          {sendError && <div className="mb-3"><ErrorState message={sendError} /></div>}
          <div className="flex gap-2">
            <label htmlFor="q" className="sr-only">{t.chat.yourQuestion}</label>
            <input id="q" value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} placeholder={t.chat.placeholder}
              className="h-11 flex-1 rounded-control border border-line px-3 focus:border-ink focus:outline-none focus:ring-2 focus:ring-accent/40" />
            <Button type="submit" loading={sending} disabled={text.trim().length < 2}>{t.chat.send}</Button>
          </div>
          <p className="mt-2 text-xs text-muted">{t.chat.safetyNote}</p>
        </form>
      </section>
    </div>
  );
}
