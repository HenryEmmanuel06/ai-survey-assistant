"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as svc from "@/services/api";
import type { JobStatus } from "@/types/api";

export const keys = {
  profile: ["profile"],
  settings: ["settings"],
  studies: ["studies"],
  earnings: ["earnings"],
  earningsSummary: ["earnings", "summary"],
  sessions: ["sessions"],
  jobs: ["jobs"],
  job: (id: string) => ["jobs", id],
  jobLogs: (id: string) => ["jobs", id, "logs"],
  surveys: ["surveys"],
  survey: (id: string) => ["surveys", id],
  responses: (id: string) => ["surveys", id, "responses"],
  testProfiles: ["test-profiles"],
  overview: ["overview"],
  activity: ["activity"],
  usageStats: ["ai-usage-stats"],
  usageLogs: ["ai-usage-logs"],
  domains: ["domains"],
  researchAccounts: ["research-accounts"],
  authorizations: (id: string) => ["research-authorizations", id],
  approvedStudies: ["approved-studies"],
  surveyFilters: ["survey-filters"],
  syntheticProfiles: ["synthetic-profiles"],
  discoveries: ["discoveries"],
  researchSessions: ["research-sessions"],
  browserState: (id: string) => ["browser-state", id],
  results: (sessionId?: string) => ["research-results", sessionId],
  skipped: (sessionId?: string) => ["research-skipped", sessionId],
  researchAnalytics: ["research-analytics"],
};

export const useProfile = () => useQuery({ queryKey: keys.profile, queryFn: svc.getProfile });
export const useSettings = () => useQuery({ queryKey: keys.settings, queryFn: svc.getSettings });
export const useStudies = () => useQuery({ queryKey: keys.studies, queryFn: () => svc.getStudies() });
export const useEarnings = () => useQuery({ queryKey: keys.earnings, queryFn: svc.getEarnings });
export const useEarningsSummary = () => useQuery({ queryKey: keys.earningsSummary, queryFn: svc.getEarningsSummary });
export const useSessions = () =>
  useQuery({ queryKey: keys.sessions, queryFn: svc.getSessions, refetchInterval: 15_000 });
export const useJobs = () =>
  useQuery({ queryKey: keys.jobs, queryFn: svc.getJobs, refetchInterval: 10_000 });
export const useJobLogs = (id: string) =>
  useQuery({ queryKey: keys.jobLogs(id), queryFn: () => svc.getJobLogs(id), refetchInterval: 5_000 });
export const useSurveys = () => useQuery({ queryKey: keys.surveys, queryFn: svc.getSurveys });
export const useSurvey = (id: string) => useQuery({ queryKey: keys.survey(id), queryFn: () => svc.getSurvey(id) });
export const useSurveyResponses = (id: string) =>
  useQuery({ queryKey: keys.responses(id), queryFn: () => svc.getSurveyResponses(id) });
export const useTestProfiles = () => useQuery({ queryKey: keys.testProfiles, queryFn: svc.getTestProfiles });
export const useOverview = () =>
  useQuery({ queryKey: keys.overview, queryFn: svc.getOverview, refetchInterval: 30_000 });
export const useActivity = () => useQuery({ queryKey: keys.activity, queryFn: svc.getActivity });
export const useUsageStats = () => useQuery({ queryKey: keys.usageStats, queryFn: svc.getUsageStats });
export const useUsageLogs = () => useQuery({ queryKey: keys.usageLogs, queryFn: svc.getUsageLogs });
export const useDomains = () => useQuery({ queryKey: keys.domains, queryFn: svc.getDomains });

function useInvalidate(...queryKeys: unknown[][]) {
  const qc = useQueryClient();
  return () => queryKeys.forEach((k) => qc.invalidateQueries({ queryKey: k }));
}

export function useCreateStudy() {
  const invalidate = useInvalidate(keys.studies, keys.overview);
  return useMutation({ mutationFn: svc.createStudy, onSuccess: invalidate });
}
export function useUpdateStudy() {
  const invalidate = useInvalidate(keys.studies, keys.overview);
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: object }) => svc.updateStudy(id, body),
    onSuccess: invalidate,
  });
}
export function useDeleteStudy() {
  const invalidate = useInvalidate(keys.studies, keys.overview);
  return useMutation({ mutationFn: svc.deleteStudy, onSuccess: invalidate });
}
export function useCreateEarning() {
  const invalidate = useInvalidate(keys.earnings, keys.earningsSummary, keys.overview);
  return useMutation({ mutationFn: svc.createEarning, onSuccess: invalidate });
}
export function useDeleteEarning() {
  const invalidate = useInvalidate(keys.earnings, keys.earningsSummary, keys.overview);
  return useMutation({ mutationFn: svc.deleteEarning, onSuccess: invalidate });
}
export function useCreateJob() {
  const invalidate = useInvalidate(keys.jobs, keys.sessions, keys.overview);
  return useMutation({ mutationFn: svc.createJob, onSuccess: invalidate });
}
function useJobAction(fn: (id: string) => Promise<unknown>) {
  const invalidate = useInvalidate(keys.jobs, keys.sessions);
  return useMutation({ mutationFn: fn, onSuccess: invalidate });
}
export const usePauseJob = () => useJobAction(svc.pauseJob);
export const useResumeJob = () => useJobAction(svc.resumeJob);
export const useCancelJob = () => useJobAction(svc.cancelJob);
export const useTerminateSession = () => useJobAction(svc.terminateSession);

export function useCreateTemplateSurvey() {
  const invalidate = useInvalidate(keys.surveys);
  return useMutation({ mutationFn: svc.createTemplateSurvey, onSuccess: invalidate });
}
export function useDeleteSurvey() {
  const invalidate = useInvalidate(keys.surveys);
  return useMutation({ mutationFn: svc.deleteSurvey, onSuccess: invalidate });
}
export function useCreateTestProfile() {
  const invalidate = useInvalidate(keys.testProfiles);
  return useMutation({ mutationFn: svc.createTestProfile, onSuccess: invalidate });
}
export function useDeleteTestProfile() {
  const invalidate = useInvalidate(keys.testProfiles);
  return useMutation({ mutationFn: svc.deleteTestProfile, onSuccess: invalidate });
}
export function useUpdateSettings() {
  const invalidate = useInvalidate(keys.settings);
  return useMutation({ mutationFn: svc.updateSettings, onSuccess: invalidate });
}
export function useUpdateProfile() {
  const invalidate = useInvalidate(keys.profile);
  return useMutation({ mutationFn: svc.updateProfile, onSuccess: invalidate });
}
// ---------------- Phase 2: Research ----------------

export const useResearchAccounts = () =>
  useQuery({ queryKey: keys.researchAccounts, queryFn: svc.getResearchAccounts });
export const useAuthorizations = (accountId: string | undefined) =>
  useQuery({
    queryKey: keys.authorizations(accountId ?? ""),
    queryFn: () => svc.getAuthorizations(accountId!),
    enabled: !!accountId,
  });
export const useApprovedStudies = () =>
  useQuery({ queryKey: keys.approvedStudies, queryFn: svc.getApprovedStudies });
export const useSurveyFilters = () =>
  useQuery({ queryKey: keys.surveyFilters, queryFn: svc.getSurveyFilters });
export const useSyntheticProfiles = () =>
  useQuery({ queryKey: keys.syntheticProfiles, queryFn: svc.getSyntheticProfiles });
export const useDiscoveries = () =>
  useQuery({ queryKey: keys.discoveries, queryFn: svc.getDiscoveries });
export const useResearchSessions = () =>
  useQuery({
    queryKey: keys.researchSessions, queryFn: svc.getResearchSessions,
    refetchInterval: 4_000,
  });
export const useBrowserState = (sessionId: string | undefined) =>
  useQuery({
    queryKey: keys.browserState(sessionId ?? ""),
    queryFn: () => svc.getBrowserState(sessionId!),
    enabled: !!sessionId,
    refetchInterval: 3_000,
  });
export const useResults = (sessionId?: string) =>
  useQuery({ queryKey: keys.results(sessionId), queryFn: () => svc.getResults(sessionId) });
export const useSkipped = (sessionId?: string) =>
  useQuery({ queryKey: keys.skipped(sessionId), queryFn: () => svc.getSkipped(sessionId) });
export const useResearchAnalytics = () =>
  useQuery({ queryKey: keys.researchAnalytics, queryFn: svc.getResearchAnalytics });

export function useCreateResearchAccount() {
  const invalidate = useInvalidate(keys.researchAccounts);
  return useMutation({ mutationFn: svc.createResearchAccount, onSuccess: invalidate });
}
export function useDeleteResearchAccount() {
  const invalidate = useInvalidate(keys.researchAccounts);
  return useMutation({ mutationFn: svc.deleteResearchAccount, onSuccess: invalidate });
}
export function useConnectAccount() {
  const invalidate = useInvalidate(keys.researchAccounts);
  return useMutation({
    mutationFn: ({ id, token }: { id: string; token: string }) => svc.connectAccount(id, token),
    onSuccess: invalidate,
  });
}
export function useDisconnectAccount() {
  const invalidate = useInvalidate(keys.researchAccounts);
  return useMutation({ mutationFn: svc.disconnectAccount, onSuccess: invalidate });
}
export function useReauthAccount() {
  const invalidate = useInvalidate(keys.researchAccounts);
  return useMutation({
    mutationFn: ({ id, token }: { id: string; token: string }) => svc.reauthAccount(id, token),
    onSuccess: invalidate,
  });
}
export function useCreateAuthorization() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: Parameters<typeof svc.createAuthorization>[1] }) =>
      svc.createAuthorization(id, body),
    onSuccess: (_d, v) => qc.invalidateQueries({ queryKey: keys.authorizations(v.id) }),
  });
}
export function useAddApprovedStudy() {
  const invalidate = useInvalidate(keys.approvedStudies);
  return useMutation({ mutationFn: svc.addApprovedStudy, onSuccess: invalidate });
}
export function useUpdateApprovedStudy() {
  const invalidate = useInvalidate(keys.approvedStudies);
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: { enabled?: boolean; name?: string; notes?: string } }) =>
      svc.updateApprovedStudy(id, body),
    onSuccess: invalidate,
  });
}
export function useRemoveApprovedStudy() {
  const invalidate = useInvalidate(keys.approvedStudies);
  return useMutation({ mutationFn: svc.removeApprovedStudy, onSuccess: invalidate });
}
export function useUpdateSurveyFilters() {
  const invalidate = useInvalidate(keys.surveyFilters);
  return useMutation({ mutationFn: svc.updateSurveyFilters, onSuccess: invalidate });
}
export function useCreateSyntheticProfile() {
  const invalidate = useInvalidate(keys.syntheticProfiles);
  return useMutation({ mutationFn: svc.createSyntheticProfile, onSuccess: invalidate });
}
export function useUpdateSyntheticProfile() {
  const invalidate = useInvalidate(keys.syntheticProfiles);
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: Partial<import("@/types/api").SyntheticProfile> }) =>
      svc.updateSyntheticProfile(id, body),
    onSuccess: invalidate,
  });
}
export function useDeleteSyntheticProfile() {
  const invalidate = useInvalidate(keys.syntheticProfiles);
  return useMutation({ mutationFn: svc.deleteSyntheticProfile, onSuccess: invalidate });
}
export function useRunDiscovery() {
  const invalidate = useInvalidate(keys.discoveries);
  return useMutation({ mutationFn: svc.runDiscovery, onSuccess: invalidate });
}
export function useStartResearchSession() {
  const invalidate = useInvalidate(keys.researchSessions);
  return useMutation({ mutationFn: svc.startResearchSession, onSuccess: invalidate });
}
export function usePauseResearchSession() {
  const invalidate = useInvalidate(keys.researchSessions);
  return useMutation({ mutationFn: svc.pauseResearchSession, onSuccess: invalidate });
}
export function useResumeResearchSession() {
  const invalidate = useInvalidate(keys.researchSessions);
  return useMutation({ mutationFn: svc.resumeResearchSession, onSuccess: invalidate });
}
export function useStopResearchSession() {
  const invalidate = useInvalidate(keys.researchSessions);
  return useMutation({ mutationFn: svc.stopResearchSession, onSuccess: invalidate });
}
export function useEmergencyStopSession() {
  const invalidate = useInvalidate(keys.researchSessions);
  return useMutation({ mutationFn: svc.emergencyStopSession, onSuccess: invalidate });
}

export type { JobStatus };
