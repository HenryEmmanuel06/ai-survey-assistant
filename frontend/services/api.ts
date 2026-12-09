import { api } from "@/lib/api";
import type {
  ActivityLog,
  AllowedDomain,
  AutomationJob,
  AutomationLog,
  BrowserSession,
  Earning,
  EarningsSummary,
  MockSurvey,
  MockSurveyDetail,
  OverviewStats,
  Profile,
  Study,
  StudyStatus,
  SurveyResponse,
  TestProfile,
  TestReport,
  UsageStats,
  UserSettings,
  AiUsageLog,
  ApprovedStudy,
  Authorization,
  BrowserState,
  Discovery,
  ResearchAccount,
  ResearchAnalytics,
  ResearchSession,
  SkippedSurvey,
  SurveyFilters,
  SurveyTestResult,
  SyntheticProfile,
} from "@/types/api";

// Profiles
export const getProfile = () => api.get<Profile>("/profiles/me");
export const updateProfile = (body: { full_name?: string; avatar_url?: string }) =>
  api.patch<Profile>("/profiles/me", body);
export const getSettings = () => api.get<UserSettings>("/profiles/me/settings");
export const updateSettings = (body: Partial<UserSettings>) =>
  api.patch<UserSettings>("/profiles/me/settings", body);
export const getTestProfiles = () => api.get<TestProfile[]>("/profiles/me/test-profiles");
export const createTestProfile = (body: { name: string; demographics?: object; preferences?: object }) =>
  api.post<TestProfile>("/profiles/me/test-profiles", body);
export const deleteTestProfile = (id: string) => api.delete(`/profiles/me/test-profiles/${id}`);

// Studies
export const getStudies = (status?: StudyStatus) =>
  api.get<Study[]>(`/studies${status ? `?status=${status}` : ""}`);
export const createStudy = (body: Partial<Study>) => api.post<Study>("/studies", body);
export const updateStudy = (id: string, body: Partial<Study>) => api.patch<Study>(`/studies/${id}`, body);
export const deleteStudy = (id: string) => api.delete(`/studies/${id}`);

// Earnings
export const getEarnings = () => api.get<Earning[]>("/earnings");
export const createEarning = (body: Partial<Earning>) => api.post<Earning>("/earnings", body);
export const deleteEarning = (id: string) => api.delete(`/earnings/${id}`);
export const getEarningsSummary = () => api.get<EarningsSummary>("/earnings/summary");

// Sessions
export const getSessions = () => api.get<BrowserSession[]>("/sessions");
export const terminateSession = (id: string) => api.post<BrowserSession>(`/sessions/${id}/terminate`);

// Automation
export const getJobs = () => api.get<AutomationJob[]>("/automation/jobs");
export const createJob = (body: {
  mock_survey_id?: string;
  start_url?: string;
  test_profile_id?: string;
  use_ai_answers?: boolean;
}) => api.post<AutomationJob>("/automation/jobs", body);
export const getJob = (id: string) => api.get<AutomationJob>(`/automation/jobs/${id}`);
export const getJobLogs = (id: string) => api.get<AutomationLog[]>(`/automation/jobs/${id}/logs`);
export const getJobReport = (id: string) => api.get<TestReport>(`/automation/jobs/${id}/report`);
export const pauseJob = (id: string) => api.post<AutomationJob>(`/automation/jobs/${id}/pause`);
export const resumeJob = (id: string) => api.post<AutomationJob>(`/automation/jobs/${id}/resume`);
export const cancelJob = (id: string) => api.post<AutomationJob>(`/automation/jobs/${id}/cancel`);

// Mock surveys
export const getSurveys = () => api.get<MockSurvey[]>("/mock-surveys");
export const getSurvey = (id: string) => api.get<MockSurveyDetail>(`/mock-surveys/${id}`);
export const createSurvey = (body: { title: string; description?: string; config?: object; questions?: object[] }) =>
  api.post<MockSurveyDetail>("/mock-surveys", body);
export const createTemplateSurvey = () => api.post<MockSurveyDetail>("/mock-surveys/template");
export const deleteSurvey = (id: string) => api.delete(`/mock-surveys/${id}`);
export const getSurveyResponses = (id: string) => api.get<SurveyResponse[]>(`/mock-surveys/${id}/responses`);

// AI
export const explainQuestion = (question_text: string, context?: string) =>
  api.post<{ explanation: string; answer_hint: string | null; ambiguity_flags: string[] }>(
    "/ai/explain", { question_text, context });
export const summarizeText = (text: string, max_sentences = 5) =>
  api.post<{ summary: string }>("/ai/summarize", { text, max_sentences });
export const analyzeUsability = (questions: object[]) =>
  api.post<{ issues: { severity: string; issue: string; suggestion: string }[]; overall_score: number }>(
    "/ai/usability", { questions });
export const getUsageLogs = () => api.get<AiUsageLog[]>("/ai/usage");
export const getUsageStats = () => api.get<UsageStats>("/ai/usage/stats");

// Stats
export const getOverview = () => api.get<OverviewStats>("/stats/overview");
export const getActivity = () => api.get<ActivityLog[]>("/stats/activity");

// Domains
export const getDomains = () => api.get<AllowedDomain[]>("/domains");

// ---------------- Phase 2: Research automation ----------------

// Accounts
export const getResearchAccounts = () => api.get<ResearchAccount[]>("/research/accounts");
export const createResearchAccount = (body: { label: string; environment?: string; base_url?: string }) =>
  api.post<ResearchAccount>("/research/accounts", body);
export const deleteResearchAccount = (id: string) => api.delete(`/research/accounts/${id}`);
export const connectAccount = (id: string, token: string) =>
  api.post<ResearchAccount>(`/research/accounts/${id}/connect`, { token });
export const disconnectAccount = (id: string) =>
  api.post<ResearchAccount>(`/research/accounts/${id}/disconnect`);
export const reauthAccount = (id: string, token: string) =>
  api.post<ResearchAccount>(`/research/accounts/${id}/reauth`, { token });
export const getAuthorizations = (id: string) =>
  api.get<Authorization[]>(`/research/accounts/${id}/authorizations`);
export const createAuthorization = (id: string, body: {
  reference: string; scope_description: string; allowed_origins?: string[]; approved_study_ids?: string[];
}) => api.post<Authorization>(`/research/accounts/${id}/authorizations`, body);

// Approved studies
export const getApprovedStudies = () => api.get<ApprovedStudy[]>("/research/studies");
export const addApprovedStudy = (body: {
  study_identifier: string; name: string; account_id?: string; enabled?: boolean; notes?: string;
}) => api.post<ApprovedStudy>("/research/studies", body);
export const updateApprovedStudy = (id: string, body: { enabled?: boolean; name?: string; notes?: string }) =>
  api.patch<ApprovedStudy>(`/research/studies/${id}`, body);
export const removeApprovedStudy = (id: string) => api.delete(`/research/studies/${id}`);

// Filters
export const getSurveyFilters = () => api.get<SurveyFilters>("/research/filters");
export const updateSurveyFilters = (body: Partial<SurveyFilters>) =>
  api.put<SurveyFilters>("/research/filters", body);

// Synthetic profiles
export const getSyntheticProfiles = () => api.get<SyntheticProfile[]>("/research/profiles");
export const createSyntheticProfile = (body: Partial<SyntheticProfile>) =>
  api.post<SyntheticProfile>("/research/profiles", body);
export const updateSyntheticProfile = (id: string, body: Partial<SyntheticProfile>) =>
  api.patch<SyntheticProfile>(`/research/profiles/${id}`, body);
export const deleteSyntheticProfile = (id: string) => api.delete(`/research/profiles/${id}`);

// Discovery
export const getDiscoveries = () => api.get<Discovery[]>("/research/discoveries");
export const runDiscovery = () =>
  api.post<{ discovered: number; updated: number; source: string }>("/research/discover");

// Sessions
export const getResearchSessions = () => api.get<ResearchSession[]>("/research/sessions");
export const startResearchSession = (body: {
  account_id: string; synthetic_profile_id?: string; mode: "manual_review" | "autonomous";
}) => api.post<ResearchSession>("/research/sessions", body);
export const getResearchSession = (id: string) => api.get<ResearchSession>(`/research/sessions/${id}`);
export const pauseResearchSession = (id: string) =>
  api.post<ResearchSession>(`/research/sessions/${id}/pause`);
export const resumeResearchSession = (id: string) =>
  api.post<ResearchSession>(`/research/sessions/${id}/resume`);
export const stopResearchSession = (id: string) =>
  api.post<ResearchSession>(`/research/sessions/${id}/stop`);
export const emergencyStopSession = (id: string) =>
  api.post<ResearchSession>(`/research/sessions/${id}/emergency-stop`);
export const getBrowserState = (id: string) =>
  api.get<BrowserState>(`/research/sessions/${id}/browser`);

// Results + analytics
export const getResults = (sessionId?: string) =>
  api.get<SurveyTestResult[]>(`/research/results${sessionId ? `?session_id=${sessionId}` : ""}`);
export const getSkipped = (sessionId?: string) =>
  api.get<SkippedSurvey[]>(`/research/skipped${sessionId ? `?session_id=${sessionId}` : ""}`);
export const getResearchAnalytics = () => api.get<ResearchAnalytics>("/research/analytics");

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
export const exportUrl = (format: "csv" | "json") => `${API_BASE}/research/analytics/export?format=${format}`;
