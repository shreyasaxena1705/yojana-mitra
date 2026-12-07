import type { ReactNode } from "react";

import { Tag } from "@/components/ui";
import { cx, sentenceCase } from "@/utils/format";

const TONE: Record<string, "plain" | "ink" | "warn" | "good" | "bad"> = {
  ACTIVE: "good", APPROVED: "good", COMPLETE: "good", PUBLISHED: "good",
  DRAFT: "plain", ARCHIVED: "plain", SUPERSEDED: "plain", REJECTED: "bad", FAILED: "bad",
  QUEUED: "ink", PROCESSING: "ink", SCHEDULED: "ink", REASSESSMENT_QUEUED: "ink",
  PENDING_REVIEW: "warn", NEEDS_REVIEW: "warn", PENDING: "warn",
  HIGH: "bad", MEDIUM: "warn", LOW: "plain", UNKNOWN: "warn",
};
const LABEL: Record<string, string> = { PENDING_REVIEW: "Waiting for review", NEEDS_REVIEW: "Waiting for review",
  FAILED: "Processing failed", PROCESSING: "Processing", QUEUED: "Queued" };

export function StateTag({ value }: { value: string | null | undefined }) {
  if (!value) return null;
  return <Tag tone={TONE[value] ?? "plain"}>{LABEL[value] ?? sentenceCase(value)}</Tag>;
}

export function Table({ head, children, empty }: { head: string[]; children: ReactNode; empty?: ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-card border border-line bg-surface">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line bg-paper text-muted">
          <tr>{head.map((h) => <th key={h} scope="col" className="px-4 py-2.5 font-semibold">{h}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-line">{children}</tbody>
      </table>
      {empty}
    </div>
  );
}

export function Td({ children, className }: { children: ReactNode; className?: string }) {
  return <td className={cx("px-4 py-3 align-top", className)}>{children}</td>;
}

export function JsonEditor({ value, onChange, label, error, rows = 16 }: {
  value: string; onChange: (v: string) => void; label: string; error?: string | null; rows?: number;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label className="text-sm font-semibold">{label}
        <textarea value={value} onChange={(e) => onChange(e.target.value)} rows={rows} spellCheck={false}
          className={cx("mt-1.5 block w-full rounded-control border bg-[#FBFCFD] p-3 font-[ui-monospace,Menlo,monospace] text-[13px] leading-5 focus:border-ink focus:outline-none",
            error ? "border-danger" : "border-line")} />
      </label>
      {error && <p className="text-sm font-medium text-danger">{error}</p>}
    </div>
  );
}

export function parseJson(text: string): { value: unknown; error: string | null } {
  try { return { value: JSON.parse(text), error: null }; } catch (e) { return { value: null, error: `Not valid JSON: ${(e as Error).message}` }; }
}
