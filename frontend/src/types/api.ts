// Types mirror the backend response shapes (spec §11). snake_case is kept on purpose.

export type Role = "CITIZEN" | "CONTENT_MANAGER" | "ADMIN";
export type AssessmentStatus = "POTENTIALLY_ELIGIBLE" | "MORE_INFORMATION_REQUIRED" | "NOT_ELIGIBLE";
export type Outcome = "PASS" | "FAIL" | "UNKNOWN" | "NOT_APPLICABLE";

export interface Envelope<T> { data: T; meta: { request_id: string } }
export interface Page<T> { items: T[]; page: number; page_size: number; total: number }
export interface ApiErrorBody {
  error: { code: string; message: string; details: { field: string; issue: string }[]; request_id: string };
}

export interface User {
  id: string; email: string; display_name: string; role: Role; preferred_language?: "en" | "hi";
  is_active: boolean; created_at: string; deletion_requested_at: string | null;
}
export interface AuthResult { user: User; access_token: string; expires_in: number }

export interface Profile {
  profile_id?: string; profile_version?: number;
  full_name: string; date_of_birth: string | null; gender: string; state_code: string | null;
  district_code: string | null; location_type: string; occupation_code: string | null;
  education_level: string | null; annual_family_income_band: string | null; annual_family_income: number | null;
  social_category: string; disability_status: string; landholding_band: string | null; farmer_type: string | null;
  consent_for_matching: boolean; consent_at?: string | null; updated_at?: string;
}
export interface Completion { percent: number; missing: string[] }

export interface ConditionResult {
  id: string; field: string; requirement: string; outcome: Outcome; mandatory: boolean; message: string;
  source_ref: string | null;
}
export interface Assessment {
  id: string; scheme_id: string; scheme_name?: string; status: AssessmentStatus; summary: string;
  profile_version: number; rule_version: number; conditions: ConditionResult[]; missing_fields: string[];
  source_refs: string[]; assessed_at: string; created_at: string; profile_snapshot?: Profile | null;
}

export interface Benefit { title: string; amount: string | null; conditions: string | null; source_ref: string | null }
export interface SchemeCard {
  id: string; scheme_code: string; name: string; department: string; government_level: "CENTRAL" | "STATE";
  state_scope: string[]; category: string; summary: string; is_demo: boolean; status: string;
  last_verified_at: string | null; content_changed_at: string | null;
  assessment_status: AssessmentStatus | null; assessment_reason: string | null; is_saved: boolean | null;
  active_rule_version?: number | null;
}
export interface Source {
  document_id: string; document_version_id: string; title: string; issuer: string; document_type: string;
  version_label: string; publication_date: string | null; effective_date: string | null; retrieved_at: string | null;
  url: string | null; page_count: number | null;
}
export interface SchemeDetail extends Omit<SchemeCard, "assessment_status" | "assessment_reason"> {
  benefits: Benefit[]; eligibility_summary: string; required_documents: string[]; application_steps: string[];
  official_url: string | null; updated_at: string; assessment: Assessment | null; sources: Source[];
  rule_version: number | null; has_active_rules: boolean;
}

export interface Dashboard {
  profile: Profile | null; completion: Completion; consent_for_matching: boolean;
  counts: Record<AssessmentStatus | "saved" | "active_schemes", number>;
  potentially_eligible: SchemeCard[]; more_information_required: SchemeCard[]; not_eligible: SchemeCard[];
  saved: SchemeCard[]; recently_updated: SchemeCard[]; last_assessed_at: string | null;
}

export interface Citation {
  document_id: string; document_version_id: string; chunk_id?: string; title: string; issuer: string;
  version_label?: string | null; publication_date?: string | null; page: number | null; section: string | null;
  quote: string; url: string | null;
}
export interface ChatSession { id: string; title: string; scheme_id: string | null; created_at: string; updated_at: string | null }
export interface ChatMessage {
  message_id: string; role: "user" | "assistant"; content: string; answer: string | null; citations: Citation[];
  grounded: boolean | null; message: string | null; feedback: string | null; created_at: string;
}

export type Vocab = Record<
  "states" | "location_types" | "occupations" | "education_levels" | "income_bands" | "social_categories" |
  "genders" | "disability" | "landholding_bands" | "farmer_types" | "categories",
  Record<string, string>
>;
export interface ServerStatus {
  llm_configured: boolean; embedding_provider: string; semantic_embeddings: boolean; email_configured: boolean;
  max_upload_mb: number;
}

// Admin
export interface Rule {
  id: string; scheme_id: string; version: number; rule_json: Record<string, unknown>; status: string;
  effective_from: string | null; effective_to: string | null; source_document_version_id: string | null;
  notes: string | null; created_at: string; approved_at: string | null;
}
export interface Job {
  id: string; job_type: string; status: string; current_step: string | null; error_message: string | null;
  attempts: number; document_version_id: string | null; created_at: string; started_at: string | null;
  finished_at: string | null;
}
export interface DocVersion {
  id: string; document_id: string; version_label: string; publication_date: string | null;
  effective_date: string | null; source_url: string | null; original_filename: string; size_bytes: number;
  checksum: string; page_count: number | null; extraction_status: string; approval_status: string; status: string;
  warnings: string[]; review_notes: string | null; created_at: string; job: Job | null;
  pages?: { page: number; text: string; ocr: boolean }[];
  suggested_fields?: {
    sections: Record<string, { heading: string; page: number; text: string }>;
    found: Record<"urls" | "amounts" | "ages", { value: string; page: number }[]>;
    warnings: string[]; note: string;
  };
  document?: { id: string; title: string; issuer: string; scheme_id: string | null };
}
export interface DocumentRecord {
  id: string; title: string; issuer: string; document_type: string; official_url: string | null; status: string;
  scheme_id: string | null; scheme_name: string | null; current_version_id: string | null; created_at: string;
  versions: DocVersion[];
}
export interface PolicyChange {
  id: string; scheme_id: string | null; scheme_name: string | null; old_document_version_id: string | null;
  new_document_version_id: string; change_category: string; summary: string; old_text: string | null;
  new_text: string | null; old_source_ref: string | null; new_source_ref: string | null;
  impact_level: "LOW" | "MEDIUM" | "HIGH" | "UNKNOWN";
  proposed_rule_change: { edits?: { condition_id: string; field: string; old_value: unknown; new_value: unknown }[];
    rule_json?: Record<string, unknown>; note?: string } | null;
  review_status: string; review_notes: string | null; reviewed_at: string | null; effective_from: string | null;
  published_at: string | null; reassessment_status: string | null; created_at: string;
  old_version?: { id: string; version_label: string; approval_status: string } | null;
  new_version?: { id: string; version_label: string; approval_status: string } | null;
  active_rule?: { version: number; rule_json: Record<string, unknown> } | null;
}
export interface AuditEntry {
  id: string; actor_id: string | null; actor_email: string | null; action: string; target_type: string;
  target_id: string | null; metadata: Record<string, unknown>; created_at: string;
}
export interface Overview {
  schemes: Record<string, number>; active_documents: number;
  pending_reviews: { document_versions: number; policy_changes: number; rules: number };
  failed_jobs: number; running_jobs: number; users: number;
  recent_actions: { action: string; target_type: string; target_id: string | null; created_at: string }[];
}
