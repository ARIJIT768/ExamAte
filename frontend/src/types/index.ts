export interface University {
  id: string;
  name: string;
  short_name: string;
  code: string;
  location: string;
}

export interface Regulation {
  id: string;
  university: string;
  university_name: string;
  code: string;
  name: string;
  effective_from_year: number;
  description: string;
  is_active: boolean;
}

export interface College {
  id: string;
  university: string;
  university_name: string;
  name: string;
  code: string;
  city: string;
}

export interface Course {
  id: string;
  university: string;
  university_name: string;
  regulation?: string | null;
  regulation_code?: string | null;
  name: string;
  code: string;
  branch: string;
  duration_years: number;
  total_semesters: number;
}

export interface Semester {
  id: string;
  course: string;
  course_name: string;
  number: number;
  name: string;
}

export interface LearningOutcome {
  id: string;
  code: string;
  description: string;
  bloom_level: string;
}

export interface Unit {
  id: string;
  subject: string;
  unit_number: number;
  title: string;
  description: string;
  topics: string[];
  contact_hours: number;
  weightage_percent: number;
  learning_outcomes: LearningOutcome[];
}

export interface Syllabus {
  id: string;
  title: string;
  modules_summary: string;
  modules: Array<{ module: number; title: string; topics: string }>;
}

export interface Subject {
  id: string;
  semester: string;
  semester_number: number;
  semester_name: string;
  course_id: string;
  course_name: string;
  regulation?: string | null;
  regulation_code?: string | null;
  name: string;
  code: string;
  credits: string;
  description: string;
  is_elective: boolean;
  syllabus?: Syllabus | null;
  units?: Unit[];
}

export interface ExamBlueprintSection {
  name: string;
  instructions: string;
  question_count: number;
  required_attempts: number;
  marks_each: number;
  question_type: string;
}

export interface ExamBlueprint {
  blueprint_id: string;
  duration_minutes: number;
  maximum_marks: number;
  sections: ExamBlueprintSection[];
}

export interface ExamPattern {
  id: string;
  university_name: string;
  regulation?: string | null;
  regulation_code?: string | null;
  name: string;
  blueprint_id?: string;
  total_marks: number;
  external_marks: number;
  internal_marks: number;
  duration_minutes: number;
  structure: Record<string, unknown>;
  blueprint?: ExamBlueprint;
  is_validated_blueprint?: boolean;
  description: string;
}

export interface StudentProfile {
  id: string;
  university: string | null;
  university_name: string | null;
  regulation?: string | null;
  regulation_code?: string | null;
  college: string | null;
  college_name: string;
  course: string | null;
  course_name: string | null;
  current_semester: string | null;
  semester_name: string | null;
  semester_number: number;
  enrollment_id: string;
  preferred_subject_ids: string[];
  updated_at: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "student" | "admin";
  is_email_verified?: boolean;
  email_verified_at?: string | null;
  dpdp_consent_accepted?: boolean;
  dpdp_consent_at?: string | null;
  privacy_notice_version?: string;
  is_adult_attested?: boolean;
  date_joined: string;
  profile: StudentProfile;
}

export interface DocumentItem {
  id: string;
  owner: string;
  owner_email: string;
  owner_name: string;
  is_owner: boolean;
  original_filename: string;
  file_size: number;
  file_type: string;
  document_category: "notes" | "pyq" | "university_paper" | "syllabus" | "reference" | "assignment" | "other";
  upload_timestamp: string;
  course: string | null;
  course_name: string | null;
  semester: string | null;
  semester_name: string | null;
  subject: string | null;
  subject_name: string | null;
  subject_code: string | null;
  description: string;
  processing_status: "pending" | "processing" | "completed" | "failed" | "scanned_unsupported";
  processing_progress: number;
  extraction_status: string;
  page_count: number;
  chunk_count: number;
  processing_error: string;
  ocr_applied?: boolean;
  ocr_pages_processed?: number;
  malware_scan_status?: string;
  rights_attested?: boolean;
  visibility: "private" | "shared" | "group";
  group_share_approved: boolean;
  shared_with_count: number;
  updated_at: string;
}

export interface DocumentShare {
  id: string;
  shared_with: string;
  shared_with_email: string;
  shared_with_name: string;
  created_at: string;
}

export interface MessageSource {
  id?: string;
  document?: string | null;
  document_id?: string;
  chunk_id?: string;
  document_name: string;
  page_number: number;
  chunk_index: number;
  relevance_score: number;
  snippet: string;
}

export interface ChatMessage {
  id: string;
  conversation: string;
  sender: "user" | "assistant" | "system";
  content: string;
  mode: ExamMode;
  ai_model: string;
  has_sufficient_context: boolean;
  grounding_status?: "grounded" | "partially_grounded" | "insufficient_sources";
  sources: MessageSource[];
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  subject: string | null;
  subject_name: string | null;
  subject_code: string | null;
  selected_document_ids: string[];
  message_count: number;
  last_message_preview: string;
  created_at: string;
  updated_at: string;
}

export type ExamMode =
  | "normal"
  | "exam_10"
  | "short_2"
  | "short_5"
  | "summary"
  | "mcq"
  | "revision_notes"
  | "practice"
  | "evaluate";

export interface UsageAccount {
  id: string;
  plan_tier: "free" | "plus" | "department";
  monthly_credits_limit: number;
  credits_used: number;
  credits_reserved: number;
  credits_remaining: number;
  ocr_pages_limit: number;
  ocr_pages_used: number;
  ocr_pages_remaining: number;
  exports_limit: number;
  exports_used: number;
  exports_remaining: number;
  storage_limit_bytes: number;
  period_start: string;
  updated_at: string;
}

export interface UsageLedgerEntry {
  id: string;
  task_class: string;
  provider_slug: string;
  model_id: string;
  credits_charged: number;
  input_tokens: number;
  output_tokens: number;
  neurons_used: number;
  latency_ms: number;
  estimated_cost_usd: string;
  status: "settled" | "refunded" | "failed";
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface UsageSummaryResponse {
  account: UsageAccount;
  credit_weights: Record<string, number>;
  recent_entries: UsageLedgerEntry[];
  routing_mode?: string;
  routing_label?: string;
}

export interface AIProviderStatus {
  id: string;
  slug: string;
  name: string;
  is_enabled: boolean;
  allows_consumer_use: boolean;
  allows_under_18: boolean;
  trains_on_data: boolean;
  approved_for_private_uploads: boolean;
  daily_budget_units: number;
  daily_used_units: number;
  budget_usage_percent: number;
  alert_threshold_notified: number;
  health: {
    state: string;
    consecutive_failures: number;
    retry_after: string | null;
    last_error: string;
    last_checked_at: string;
  } | null;
  models: Array<{
    id: string;
    model_id: string;
    display_name: string;
    task_classes: string[];
    priority: number;
    is_enabled: boolean;
  }>;
}

export interface AdminTelemetryResponse {
  providers: AIProviderStatus[];
  telemetry: {
    total_calls: number;
    total_credits: number;
    total_tokens: number;
    total_neurons: number;
    total_cost_usd: number;
    avg_latency_ms: number;
    p50_latency_ms: number;
    p95_latency_ms: number;
    p50_cost_usd: number;
    p95_cost_usd: number;
  };
}

export interface QuestionPaperItem {
  id: string;
  section_index: number;
  section_name: string;
  section_instructions: string;
  required_attempts: number;
  question_number: string;
  question_text: string;
  question_type: string;
  marks: number;
  unit_number: number | null;
  unit_title: string;
  difficulty: string;
  options: string[];
  correct_answer: string;
  marking_rubric: string[];
  source_chunk_ids: string[];
}

export interface QuestionPaper {
  id: string;
  subject: string | null;
  subject_name: string | null;
  subject_code: string | null;
  exam_pattern: string | null;
  title: string;
  blueprint_id: string;
  duration_minutes: number;
  maximum_marks: number;
  difficulty: string;
  source_grounded: boolean;
  grounding_status: string;
  validation_report: {
    is_valid?: boolean;
    errors?: string[];
    warnings?: string[];
    unit_coverage?: number[];
    verified_citation_count?: number;
    stripped_citation_count?: number;
  };
  ai_model: string;
  items: QuestionPaperItem[];
  created_at: string;
}

export interface GeneratedNote {
  id: string;
  subject: string | null;
  subject_name: string | null;
  subject_code: string | null;
  unit: string | null;
  title: string;
  content_json: {
    title: string;
    unit_title: string;
    important_definitions: Array<{ term: string; definition: string }>;
    key_formulas_or_algorithms: string[];
    core_concepts: string[];
    worked_examples: string[];
    exam_tips: string[];
    source_chunk_ids: string[];
  };
  source_chunk_ids: string[];
  grounding_status: string;
  ai_model: string;
  created_at: string;
}

export interface Flashcard {
  id: string;
  order_index: number;
  front: string;
  back: string;
  hint: string;
  difficulty: string;
  mastered: boolean;
  source_chunk_ids: string[];
}

export interface FlashcardSet {
  id: string;
  subject: string | null;
  subject_name: string | null;
  subject_code: string | null;
  title: string;
  grounding_status: string;
  ai_model: string;
  cards: Flashcard[];
  created_at: string;
}

export interface AnswerEvaluation {
  id: string;
  subject: string | null;
  subject_name: string | null;
  subject_code: string | null;
  question: string;
  student_answer: string;
  max_marks: number;
  indicative_score: number;
  evaluation_json: {
    indicative_score: number;
    max_marks: number;
    conceptual_correctness: string;
    missing_points: string[];
    strengths: string[];
    suggested_improvements: string[];
    rubric_breakdown: Array<{ criterion: string; score: number; max_score: number; feedback: string }>;
    advisory_disclaimer: string;
  };
  missing_points: string[];
  source_chunk_ids: string[];
  ai_model: string;
  created_at: string;
}

export interface ExportJob {
  id: string;
  export_type: "question_paper" | "answer_key" | "revision_notes";
  question_paper: string | null;
  generated_note: string | null;
  title: string;
  template_version: string;
  status: "queued" | "running" | "completed" | "failed";
  file_size: number;
  download_count: number;
  error_message: string;
  expires_at: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface BillingPlan {
  id: string;
  slug: string;
  name: string;
  plan_tier: string;
  price_inr: number;
  billing_cycle: string;
  monthly_credits: number;
  ocr_pages_limit: number;
  exports_limit: number;
  storage_limit_mb: number;
  features: string[];
}

export interface PrivacySummary {
  privacy_notice_version: string;
  dpdp_consent_accepted: boolean;
  dpdp_consent_at: string | null;
  is_adult_attested: boolean;
  is_email_verified: boolean;
  data_footprint: {
    owned_documents: number;
    conversations: number;
  };
  ai_processors: Array<{
    name: string;
    purpose: string;
    private_uploads_allowed: boolean;
  }>;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface IngestionVersion {
  id: string;
  version_number: number;
  source_sha256: string;
  docling_version: string;
  pipeline_version: string;
  profile: "balanced" | "digital_pdf_fast" | "scanned_pdf";
  status: string;
  source_file_retained: boolean;
  page_count: number;
  extracted_char_count: number;
  table_count: number;
  picture_count: number;
  chunk_count: number;
  warnings: string[];
  stats: {
    elapsed_seconds?: number;
    failed_pages?: number[];
    tokenizer_name?: string;
    [key: string]: unknown;
  };
  created_at: string;
}

export interface IngestionJob {
  id: string;
  document_id: string;
  document_status: string;
  document_title: string;
  original_filename: string;
  version_id: string | null;
  celery_task_id: string;
  status: string;
  stage: string;
  progress: number;
  last_completed_page: number;
  total_pages: number;
  attempt_count: number;
  error_code: string;
  error_message: string;
  warnings: string[];
  stats: Record<string, unknown>;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface IngestionDocument {
  id: string;
  title: string;
  original_filename: string;
  source_type: "upload" | "url" | "local_batch";
  source_url: string;
  publisher_or_owner: string;
  license_name: string;
  license_url: string;
  rights_status: string;
  visibility: string;
  document_category: string;
  file_size: number;
  content_sha256: string;
  page_count: number;
  chunk_count: number;
  current_version: number;
  processing_status: string;
  ingestion_stage: string;
  processing_progress: number;
  processing_error: string;
  latest_version: IngestionVersion | null;
  latest_job: IngestionJob | null;
  upload_timestamp: string;
  updated_at: string;
}

export interface IngestionImageAsset {
  id: string;
  asset_index: number;
  page_number: number;
  width: number;
  height: number;
  image_format: string;
  mime_type: string;
  file_size: number;
  checksum: string;
  caption: string;
  nearby_heading: string;
  extraction_method: "embedded_image" | "page_region_crop";
  review_status: string;
  source_url: string;
  license_name: string;
  download_url: string;
}

export interface IngestionArtifactsResponse {
  document_id: string;
  version: IngestionVersion;
  artifacts: {
    json: string;
    markdown: string;
    chunks: string;
    manifest: string;
    zip: string;
  };
  markdown_preview: string;
  manifest: Record<string, unknown>;
  images: IngestionImageAsset[];
}
