// Shared API types mirroring backend Pydantic schemas.

export type UUID = string;

export interface Profile {
  id: UUID;
  email: string;
  full_name: string | null;
  role: "user" | "admin";
  avatar_url: string | null;
  created_at: string;
}

export interface UserSettings {
  id: UUID;
  user_id: UUID;
  theme: "light" | "dark" | "system";
  preferred_ai_provider: "openai" | "gemini" | null;
  monthly_ai_budget_usd: number;
  notifications_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export type StudyStatus = "pending" | "in_progress" | "completed" | "rejected" | "abandoned";
export type PaymentStatus = "unpaid" | "pending" | "paid";

export interface Study {
  id: UUID;
  user_id: UUID;
  name: string;
  platform: string;
  url: string | null;
  researcher_name: string | null;
  estimated_duration_minutes: number | null;
  reward_amount: number;
  currency: string;
  status: StudyStatus;
  completed_at: string | null;
  payment_status: PaymentStatus;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface Earning {
  id: UUID;
  user_id: UUID;
  study_id: UUID | null;
  amount: number;
  currency: string;
  source: string;
  status: PaymentStatus;
  earned_at: string;
  created_at: string;
}

export interface EarningsPeriodTotal {
  period: string;
  total: number;
  count: number;
  currency: string;
}

export interface EarningsSummary {
  daily: EarningsPeriodTotal[];
  weekly: EarningsPeriodTotal[];
  monthly: EarningsPeriodTotal[];
  total_earned: number;
  currency: string;
}

export type SessionStatus = "starting" | "active" | "paused" | "completed" | "failed" | "terminated";
export type JobStatus = "queued" | "running" | "paused" | "completed" | "failed" | "cancelled";

export interface BrowserSession {
  id: UUID;
  user_id: UUID;
  status: SessionStatus;
  start_url: string | null;
  domain: string | null;
  metadata: Record<string, unknown>;
  started_at: string;
  ended_at: string | null;
  created_at: string;
}

export interface AutomationJob {
  id: UUID;
  user_id: UUID;
  session_id: UUID | null;
  mock_survey_id: UUID | null;
  test_profile_id: UUID | null;
  status: JobStatus;
  current_question_index: number;
  total_questions: number;
  progress_percent: number;
  error_message: string | null;
  report: TestReport | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AutomationLog {
  id: UUID;
  job_id: UUID;
  level: string;
  event_type: string;
  message: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export type QuestionType =
  | "radio" | "checkbox" | "dropdown" | "text" | "textarea"
  | "rating" | "likert" | "matrix" | "multiple_choice";

export interface QuestionOption {
  label: string;
  value: string;
}

export interface SurveyQuestion {
  id: UUID;
  survey_id: UUID;
  order_index: number;
  page_index: number;
  type: QuestionType;
  text: string;
  required: boolean;
  options: QuestionOption[];
  rows: string[];
  validation: Record<string, unknown>;
  conditional: { depends_on_question_id: string; expected_value: unknown } | null;
}

export interface MockSurvey {
  id: UUID;
  user_id: UUID;
  title: string;
  description: string | null;
  is_template: boolean;
  config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface MockSurveyDetail extends MockSurvey {
  questions: SurveyQuestion[];
}

export interface SurveyResponse {
  id: UUID;
  survey_id: UUID;
  job_id: UUID | null;
  test_profile_id: UUID | null;
  answers: Record<string, unknown>;
  validation_errors: { question_id: string; message: string }[];
  status: "in_progress" | "completed" | "validated_failed";
  completed_at: string | null;
  created_at: string;
}

export interface TestProfile {
  id: UUID;
  user_id: UUID;
  name: string;
  demographics: Record<string, unknown>;
  preferences: Record<string, unknown>;
  created_at: string;
}

export interface TestReport {
  questions_processed: number;
  successful_interactions: number;
  failed_interactions: number;
  validation_errors: { question_id: string; message: string }[];
  duration_seconds: number;
  screenshots: string[];
  ai_tokens_used: number;
  ai_cost_usd: number;
  status: string;
  details: { question: string; type: string; ok: boolean }[];
}

export interface AiUsageLog {
  id: UUID;
  provider: string;
  model: string;
  operation: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  cost_usd: number;
  latency_ms: number | null;
  status: string;
  created_at: string;
}

export interface UsageStats {
  total_tokens: number;
  total_cost_usd: number;
  calls: number;
  by_provider: Record<string, { tokens: number; cost_usd: number; calls: number }>;
  monthly_budget_usd: number;
  budget_remaining_usd: number;
}

export interface OverviewStats {
  studies_total: number;
  studies_completed: number;
  studies_pending: number;
  total_earnings: number;
  currency: string;
  active_sessions: number;
  ai_tokens_used: number;
  ai_cost_usd: number;
  automation_success_rate: number;
  automation_runs: number;
  automation_failures: number;
  recent_activity: { id: string; type: string; message: string; created_at: string }[];
}

export interface ActivityLog {
  id: string;
  type: string;
  message: string;
  created_at: string;
}

export interface AllowedDomain {
  id: UUID;
  domain: string;
  enabled: boolean;
  created_at: string;
}

export interface JobEvent {
  job_id: UUID;
  status: JobStatus;
  current_question_index?: number;
  total_questions?: number;
  progress_percent?: number;
  current_question?: string;
  message?: string;
  level?: string;
  event_type?: string;
  error_message?: string | null;
  report?: TestReport;
}

// ---------------- Phase 2: Research automation ----------------

export type ResearchAccountStatus = "disconnected" | "connecting" | "connected" | "expired" | "error";

export interface ResearchAccount {
  id: UUID;
  user_id: UUID;
  label: string;
  environment: string;
  base_url: string | null;
  status: ResearchAccountStatus;
  session_expires_at: string | null;
  connected_at: string | null;
  last_error: string | null;
  created_at: string;
}

export interface Authorization {
  id: UUID;
  account_id: UUID;
  reference: string;
  scope_description: string;
  allowed_origins: string[];
  approved_study_ids: string[];
  granted_at: string;
  expires_at: string | null;
  created_at: string;
}

export interface ApprovedStudy {
  id: UUID;
  account_id: UUID | null;
  study_identifier: string;
  name: string;
  enabled: boolean;
  notes: string | null;
  created_at: string;
}

export interface Discovery {
  id: UUID;
  account_id: UUID | null;
  external_id: string;
  title: string;
  description: string | null;
  url: string;
  estimated_duration_minutes: number | null;
  requires_camera: boolean;
  requires_microphone: boolean;
  requires_audio_recording: boolean;
  requires_video_recording: boolean;
  requires_file_upload: boolean;
  requires_external_software: boolean;
  requires_identity: boolean;
  question_categories: string[];
  eligibility: "eligible" | "ineligible" | "unknown" | "review";
  eligibility_confidence: number;
  metadata: Record<string, unknown>;
  discovered_at: string;
}

export interface SurveyFilters {
  id: UUID;
  skip_camera: boolean;
  skip_microphone: boolean;
  skip_audio_recording: boolean;
  skip_video_recording: boolean;
  skip_file_uploads: boolean;
  skip_external_software: boolean;
  skip_identity_verification: boolean;
  max_survey_duration_minutes: number;
  supported_question_types: string[];
  max_sessions_per_day: number;
  min_ai_confidence: number;
}

export interface SyntheticProfile {
  id: UUID;
  name: string;
  age_range: string | null;
  country: string | null;
  occupation: string | null;
  education: string | null;
  employment_status: string | null;
  interests: string[];
  household: Record<string, unknown>;
  tech_usage: Record<string, unknown>;
  attributes: Record<string, unknown>;
  created_at: string;
}

export type ResearchSessionStatus =
  | "idle" | "queued" | "running" | "paused" | "stopped"
  | "emergency_stopped" | "completed" | "failed";

export interface ResearchSession {
  id: UUID;
  account_id: UUID | null;
  synthetic_profile_id: UUID | null;
  status: ResearchSessionStatus;
  mode: "manual_review" | "autonomous";
  current_url: string | null;
  current_survey_id: UUID | null;
  current_question: string | null;
  questions_processed: number;
  surveys_completed: number;
  surveys_skipped: number;
  surveys_failed: number;
  ai_tokens_used: number;
  ai_cost_usd: number;
  human_interventions: number;
  emergency_stop: boolean;
  error_message: string | null;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
}

export interface BrowserState {
  session_id: UUID;
  status: string;
  current_url: string | null;
  current_survey_id: UUID | null;
  current_question: string | null;
  last_screenshot: string | null;
  navigation_history: string[];
  recent_events: {
    url: string | null;
    event_type: string;
    action: string | null;
    message: string | null;
    screenshot_path: string | null;
    created_at: string;
  }[];
}

export interface SurveyTestResult {
  id: UUID;
  session_id: UUID;
  discovery_id: UUID | null;
  status: string;
  answers: Record<string, unknown>;
  validation_report: Record<string, unknown>;
  synthetic_answers_flag: boolean;
  duration_seconds: number | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface SkippedSurvey {
  id: UUID;
  session_id: UUID;
  discovery_id: UUID | null;
  reason: string;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface ResearchAnalytics {
  surveys_discovered: number;
  surveys_eligible: number;
  surveys_completed: number;
  surveys_failed: number;
  surveys_skipped: number;
  skip_reasons: Record<string, number>;
  avg_completion_seconds: number;
  question_classification_accuracy: number;
  response_validation_accuracy: number;
  ai_tokens_used: number;
  ai_cost_usd: number;
  human_interventions: number;
}

export interface SessionEvent {
  status: string;
  current_question?: string;
  questions_processed?: number;
  message?: string;
}
