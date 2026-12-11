export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("synapse_token");
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (typeof err?.detail === "string") {
        message = err.detail;
      } else if (Array.isArray(err?.detail)) {
        message = err.detail
          .map((d: { msg?: string; loc?: string[] }) =>
            d?.loc ? `${d.loc.join(".")}: ${d.msg}` : d?.msg
          )
          .join("; ");
      }
    } catch {
      // ignore parse error
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export interface User {
  id: number;
  name: string;
  email: string;
  role: "admin" | "faculty" | "reviewer";
  department: string;
  is_active: boolean;
  created_at: string;
}

export interface Course {
  id: number;
  course_code: string;
  course_name: string;
  programme: string;
  semester: number;
  academic_year: string;
  department: string;
  credits: number;
  exam_type: string;
  total_marks: number;
  duration_minutes: number;
  created_by: number;
  created_at: string;
}

export interface CourseOutcome {
  id: number;
  course_id: number;
  co_code: string;
  description: string;
}

export interface Unit {
  id: number;
  course_id: number;
  unit_number: number;
  unit_title: string;
  topics: string[];
}

export type BloomLevel =
  | "Remember"
  | "Understand"
  | "Apply"
  | "Analyze"
  | "Evaluate"
  | "Create";

export type QuestionType = "MCQ" | "Short" | "Descriptive" | "Numerical";
export type Difficulty = "Easy" | "Medium" | "Hard";
export type QuestionStatus =
  | "Draft"
  | "Under_Validation"
  | "Invalid"
  | "AI_Corrected"
  | "Approved"
  | "Rejected"
  | "Archived";

export interface ValidationChecks {
  grammar: boolean;
  syllabus_relevance: boolean;
  co_alignment: boolean;
  bloom_alignment: boolean;
  difficulty: boolean;
  marks_suitability: boolean;
  ambiguity: boolean;
  completeness: boolean;
  duplicate: boolean;
}

export interface ValidationReport {
  valid: boolean;
  detected_bloom: string;
  confidence: number;
  syllabus_relevant: boolean;
  co_aligned: boolean;
  checks?: ValidationChecks;
  issues: string[];
  recommendation: string;
  suggested_rewrite?: string | null;
  duplicate_info?: {
    kind: string;
    duplicate: boolean;
    question_id: number | null;
    matched_text?: string | null;
    score?: number | null;
  } | null;
  ai_provider?: string;
}

export interface Question {
  id: number;
  course_id: number;
  unit_id: number;
  co_id: number;
  topic: string;
  question_text: string;
  marks: number;
  question_type: QuestionType;
  bloom_level: BloomLevel;
  difficulty: Difficulty;
  keywords: string[];
  options?: string[] | null;
  source: string;
  question_group_id?: string | null;
  status: QuestionStatus;
  validation_report?: ValidationReport | null;
  version: number;
  created_by: number;
  approved_by?: number | null;
  created_at: string;
  updated_at: string;
}

export interface QuestionVersion {
  id: number;
  question_id: number;
  version_number: number;
  question_text: string;
  bloom_level?: string | null;
  marks?: number | null;
  change_reason: string;
  ai_model?: string | null;
  changed_by: number;
  created_at: string;
}

export interface BlueprintSection {
  name: string;
  question_count: number;
  marks_per_question: number;
  optional_questions: number;
  allowed_bloom_levels: BloomLevel[];
  co_distribution: Record<string, number>;
  unit_distribution: Record<string, number>;
  question_types: QuestionType[];
  difficulty?: Difficulty | null;
}

export interface PaperBlueprint {
  id: number;
  course_id: number;
  title: string;
  exam_type: string;
  total_marks: number;
  duration_minutes: number;
  structure: { sections: BlueprintSection[] };
}

export interface PaperTemplate {
  id: number;
  name: string;
  university_name: string;
  university_subtitle: string;
  exam_name: string;
  header_text: string;
  footer_text: string;
  logo_path?: string | null;
  docx_template_path?: string | null;
  instructions: string[];
  show_page_numbers: boolean;
  show_co_bloom: boolean;
  is_default: boolean;
  created_by: number;
  created_at: string;
}

export interface PaperQuestionItem {
  id: number;
  paper_id: number;
  question_id: number;
  section_name: string;
  question_order: number;
  marks: number;
  is_optional: boolean;
  custom_label?: string | null;
  question: Question;
}

export interface QuestionPaper {
  id: number;
  title: string;
  course_id: number;
  blueprint_id: number;
  template_id?: number | null;
  academic_year: string;
  status: "Draft" | "Validated" | "Finalized";
  version: number;
  validation_summary?: {
    ready: boolean;
    valid: boolean;
    total_marks: { actual: number; expected: number; valid: boolean };
    question_count: { actual: number; expected: number; valid: boolean };
    co_distribution: Record<string, number>;
    bloom_distribution: Record<string, number>;
    unit_distribution: Record<string, number>;
    difficulty_distribution: Record<string, number>;
    syllabus_coverage: { covered_units: number; total_units: number; valid: boolean };
    duplicate_check: {
      valid: boolean;
      pairs: Array<{
        kind: string;
        order_a: number;
        order_b: number;
        score: number;
      }>;
    };
    question_validation: { valid: boolean; unapproved_ids: number[] };
    blueprint_compliance: { valid: boolean; issues: string[] };
    issues: string[];
  } | null;
  docx_path?: string | null;
  pdf_path?: string | null;
  document_hash?: string | null;
  created_by: number;
  approved_by?: number | null;
  created_at: string;
  updated_at: string;
  items?: PaperQuestionItem[];
}

export interface AuditLogItem {
  id: number;
  entity_type: string;
  entity_id: number;
  action: string;
  performed_by: number;
  performer_name?: string | null;
  metadata_json?: Record<string, unknown> | null;
  timestamp: string;
}
