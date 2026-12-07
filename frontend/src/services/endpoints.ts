// Typed wrappers for every backend endpoint the UI uses.
import { api } from "@/services/apiClient";
import type {
  Assessment, AuditEntry, AuthResult, ChatMessage, ChatSession, Completion, Dashboard, DocumentRecord, DocVersion,
  Job, Overview, Page, PolicyChange, Profile, Rule, SchemeCard, SchemeDetail, ServerStatus, Source, User, Vocab,
} from "@/types/api";

export const auth = {
  register: (b: { name: string; email: string; password: string; confirm_password: string; preferred_language?: "en" | "hi" }) =>
    api<AuthResult>("/auth/register", { method: "POST", body: b }),
  login: (b: { email: string; password: string }) => api<AuthResult>("/auth/login", { method: "POST", body: b }),
  logout: () => api<void>("/auth/logout", { method: "POST" }),
  forgot: (email: string) =>
    api<{ accepted: boolean; email_configured: boolean; message: string }>("/auth/forgot-password", { method: "POST", body: { email } }),
};

export const me = {
  get: () => api<User>("/me"),
  update: (body: string | { display_name?: string; preferred_language?: "en" | "hi" }) =>
    api<User>("/me", { method: "PATCH", body: typeof body === "string" ? { display_name: body } : body }),
  changePassword: (current_password: string, new_password: string) =>
    api<void>("/me/password", { method: "POST", body: { current_password, new_password } }),
  requestDeletion: () => api<{ deletion_requested: boolean }>("/me/deletion-request", { method: "POST" }),
  profile: () => api<{ profile: Profile | null; completion: Completion }>("/me/profile"),
  saveProfile: (p: Profile) =>
    api<{ profile_version: number; changed: boolean; profile: Profile }>("/me/profile", { method: "PUT", body: p }),
  withdrawConsent: () => api<void>("/me/profile", { method: "DELETE" }),
  dashboard: () => api<Dashboard>("/me/dashboard"),
  refreshAssessments: () => api<{ assessed: number; skipped_reason: string | null }>("/me/assessments/refresh", { method: "POST" }),
  assessments: (q: { history?: boolean; scheme_id?: string } = {}) => api<{ items: Assessment[] }>("/me/assessments", { query: q }),
  assessment: (id: string) => api<Assessment>(`/me/assessments/${id}`),
  saved: () => api<{ items: (SchemeCard & { saved_at: string })[] }>("/me/saved-schemes"),
  save: (id: string) => api<unknown>(`/me/saved-schemes/${id}`, { method: "POST" }),
  unsave: (id: string) => api<void>(`/me/saved-schemes/${id}`, { method: "DELETE" }),
};

export interface SchemeQuery {
  q?: string; category?: string; state?: string; department?: string; government_level?: string;
  assessment_status?: string; saved_only?: boolean; sort?: string; page?: number; page_size?: number;
}
export const schemes = {
  list: (q: SchemeQuery, signal?: AbortSignal) => api<Page<SchemeCard>>("/schemes", { query: { ...q }, signal }),
  get: (id: string) => api<SchemeDetail>(`/schemes/${id}`),
  sources: (id: string) => api<{ items: Source[] }>(`/schemes/${id}/sources`),
};

export const chat = {
  create: (scheme_id?: string | null) => api<ChatSession>("/chat/sessions", { method: "POST", body: { scheme_id: scheme_id ?? null } }),
  list: () => api<{ items: ChatSession[] }>("/chat/sessions"),
  messages: (id: string) => api<{ session: ChatSession; items: ChatMessage[] }>(`/chat/sessions/${id}/messages`),
  ask: (id: string, message: string) => api<ChatMessage>(`/chat/sessions/${id}/messages`, { method: "POST", body: { message } }),
  remove: (id: string) => api<void>(`/chat/sessions/${id}`, { method: "DELETE" }),
  feedback: (messageId: string, feedback: "HELPFUL" | "NOT_HELPFUL") =>
    api<void>(`/chat/messages/${messageId}/feedback`, { method: "POST", body: { feedback } }),
};

export const meta = {
  vocab: (lang?: "en" | "hi") => api<Vocab>("/meta/vocab", { query: lang ? { lang } : undefined }),
  status: () => api<ServerStatus>("/meta/status"),
};

export const admin = {
  overview: () => api<Overview>("/admin/overview"),
  schemes: (q: { q?: string; status?: string; category?: string; page?: number }) => api<Page<SchemeCard>>("/admin/schemes", { query: q }),
  scheme: (id: string) => api<SchemeDetail & { rules: Rule[] }>(`/admin/schemes/${id}`),
  createScheme: (b: unknown) => api<SchemeDetail>("/admin/schemes", { method: "POST", body: b }),
  updateScheme: (id: string, b: unknown) => api<SchemeDetail>(`/admin/schemes/${id}`, { method: "PATCH", body: b }),
  createRule: (schemeId: string, rule_json: unknown, notes?: string) =>
    api<Rule>(`/admin/schemes/${schemeId}/rules`, { method: "POST", body: { rule_json, notes } }),
  editRule: (id: string, rule_json: unknown, notes?: string) => api<Rule>(`/admin/rules/${id}`, { method: "PUT", body: { rule_json, notes } }),
  submitRule: (id: string) => api<Rule>(`/admin/rules/${id}/submit`, { method: "POST" }),
  reviewRule: (id: string, decision: "APPROVE" | "REJECT", notes?: string) =>
    api<Rule>(`/admin/rules/${id}/review`, { method: "POST", body: { decision, notes } }),
  publishRule: (id: string, effective_from?: string) =>
    api<Rule>(`/admin/rules/${id}/publish`, { method: "POST", body: { decision: "APPROVE", effective_from: effective_from || null } }),
  rules: (status?: string) => api<{ items: (Rule & { scheme_name: string | null })[] }>("/admin/rules", { query: { status } }),
  testRule: (rule_json: unknown, profiles: unknown[]) =>
    api<{ results: { index: number; status: string; summary: string; conditions: Assessment["conditions"]; missing_fields: string[] }[] }>(
      "/admin/rules/test", { method: "POST", body: { rule_json, profiles } }),
  documents: (q: { q?: string; scheme_id?: string; page?: number }) => api<Page<DocumentRecord>>("/admin/documents", { query: q }),
  document: (id: string) => api<DocumentRecord>(`/admin/documents/${id}`),
  upload: (form: FormData) => api<{ document_version: DocVersion; job_id: string }>("/admin/documents", { method: "POST", form }),
  archiveDocument: (id: string) => api<void>(`/admin/documents/${id}`, { method: "DELETE" }),
  version: (id: string) => api<DocVersion>(`/admin/document-versions/${id}`),
  reviewVersion: (id: string, decision: "APPROVE" | "REJECT", notes?: string) =>
    api<DocVersion>(`/admin/document-versions/${id}/review`, { method: "POST", body: { decision, notes } }),
  reprocess: (versionId: string) => api<{ job: Job }>(`/admin/documents/${versionId}/reprocess`, { method: "POST" }),
  changes: (q: { status?: string; page?: number }) => api<Page<PolicyChange>>("/admin/policy-changes", { query: q }),
  change: (id: string) => api<PolicyChange>(`/admin/policy-changes/${id}`),
  reviewChange: (id: string, b: { decision: "APPROVE" | "REJECT"; notes?: string; rule_json?: unknown; effective_from?: string | null }) =>
    api<PolicyChange>(`/admin/policy-changes/${id}/review`, { method: "POST", body: b }),
  publishChange: (id: string) => api<PolicyChange>(`/admin/policy-changes/${id}/publish`, { method: "POST" }),
  audit: (q: Record<string, unknown>) => api<Page<AuditEntry> & { actions: string[] }>("/admin/audit-logs", { query: q }),
  users: (q: { q?: string; page?: number }) => api<Page<User>>("/admin/users", { query: q }),
  setRole: (id: string, role: string) => api<User>(`/admin/users/${id}/role`, { method: "PATCH", body: { role } }),
};
