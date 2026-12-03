import { type QueryClient, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, postJson } from "./client";
import type { Behavior, Codebook, CodebookChange, CoachingPlan, Health, ProposalResponse, ReviewExport, ReviewResponse, RunEvent, Session, SessionSummary, Step } from "./types";

const keys = {
  coachingPlan: (id: string) => ["session", id, "coaching-plan"] as const,
  health: ["health"] as const,
  behaviors: ["behaviors"] as const,
  codebook: ["codebook"] as const,
  codebookChanges: ["codebook", "changes"] as const,
  proposal: (id: string) => ["session", id, "proposal"] as const,
  sessions: ["sessions"] as const,
  session: (id: string) => ["session", id] as const,
};

/** A session's state changed: refetch it and the sidebar list, whose status badge depends on it. */
// keys.session(id) prefixes keys.proposal(id), so the proposal is refetched too.
const refreshSession = (qc: QueryClient, id: string) =>
  Promise.all([qc.invalidateQueries({ queryKey: keys.session(id) }), qc.invalidateQueries({ queryKey: keys.sessions })]);

export const useHealth = () =>
  useQuery({ queryKey: keys.health, queryFn: () => api<Health>("/api/health"), refetchInterval: 30_000 });

export function useBehaviors() {
  const query = useQuery({ queryKey: keys.behaviors, queryFn: () => api<Behavior[]>("/api/behaviors"), staleTime: Infinity });
  const list = query.data ?? [];
  return { ...query, list, byId: new Map(list.map((b) => [b.id, b])) };
}

export const useCodebook = () =>
  useQuery({ queryKey: keys.codebook, queryFn: () => api<Codebook>("/api/codebook"), staleTime: Infinity });

/** The sidebar list. Polls only while some run is going, so other tabs' runs show up too. */
export const useSessions = () =>
  useQuery({
    queryKey: keys.sessions,
    queryFn: () => api<SessionSummary[]>("/api/sessions"),
    refetchInterval: (q) => (q.state.data?.some((s) => s.run_status === "running") ? 5_000 : false),
  });

export const useSession = (id: string) =>
  useQuery({ queryKey: keys.session(id), queryFn: () => api<Session>(`/api/sessions/${id}`) });

export const useCoachingPlan = (id: string, enabled = true) =>
  useQuery({
    queryKey: keys.coachingPlan(id),
    queryFn: () => api<CoachingPlan | null>(`/api/sessions/${id}/coaching-plan`),
    enabled,
  });

export function useSaveCoachingPlan(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (plan: CoachingPlan) => api<CoachingPlan>(`/api/sessions/${id}/coaching-plan`, {
      method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(plan),
    }),
    onSuccess: (plan) => qc.setQueryData(keys.coachingPlan(id), plan),
  });
}

/** Start Run 1 of a new session. A failure here is not fatal: the session page offers Start again. */
async function startRun1(id: string): Promise<string> {
  await postJson(`/api/sessions/${id}/run`, {}).catch(() => undefined);
  return id;
}

/** Save both transcripts before either analysis starts. */
export function useCreateSessionPair() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (form: FormData) =>
      api<{ before: string; after: string }>("/api/session-pairs", { method: "POST", body: form }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.sessions }),
  });
}

/** Create a session and start Run 1 right away. Resolves to the new id even if the run could not start. */
export function useCreateSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (form: FormData) =>
      startRun1((await api<{ id: string }>("/api/sessions", { method: "POST", body: form })).id),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.sessions }),
  });
}

/** A new session from the same upload with the current codebook; resolves to the new id. */
export function useRerunSession(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => startRun1((await postJson<{ id: string }>(`/api/sessions/${id}/rerun`, {})).id),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.sessions }),
  });
}

export function useRenameSession(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (title: string) =>
      api<{ title: string }>(`/api/sessions/${id}`, {
        method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title }),
      }),
    onSuccess: () => refreshSession(qc, id),
  });
}

export function useDeleteSession(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<{ deleted: string }>(`/api/sessions/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.removeQueries({ queryKey: keys.session(id) });
      return qc.invalidateQueries({ queryKey: keys.sessions });
    },
  });
}

export function useRunSession(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => postJson<{ status: string }>(`/api/sessions/${id}/run`, {}),
    onSuccess: () => refreshSession(qc, id),
  });
}

export function useSubmitReview(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ body, proposeCodebook }: { body: ReviewExport; proposeCodebook: boolean }) =>
      postJson<ReviewResponse>(`/api/sessions/${id}/review?propose_codebook=${proposeCodebook}`, body),
    onSuccess: () => refreshSession(qc, id),
  });
}

export interface LiveRun {
  step?: Step;
  progress?: { done: number; total: number };
}

/**
 * Follow a session's run over server-sent events. The stream replays the current run's events, so opening it
 * late is fine. Bump `generation` after starting a new run to reconnect. When the run ends, the session is refetched.
 */
export function useRunEvents(id: string, generation: number): LiveRun {
  const qc = useQueryClient();
  const [live, setLive] = useState<LiveRun>({});
  useEffect(() => {
    setLive({});
    const source = new EventSource(`/api/sessions/${id}/events`);
    source.onmessage = (message: MessageEvent<string>) => {
      const event = JSON.parse(message.data) as RunEvent;
      switch (event.type) {
        case "tool_result":
          setLive((l) => ({ ...l, step: event.step }));
          break;
        case "progress":
          setLive((l) => ({ ...l, progress: { done: event.done, total: event.total } }));
          break;
        case "proposal_start": // the report is saved by now
        case "proposal_ready":
        case "proposal_failed":
          void refreshSession(qc, id);
          break;
        case "done":
        case "failed":
        case "idle":
          source.close();
          void refreshSession(qc, id);
      }
    };
    return () => source.close();
  }, [id, generation, qc]);
  return live;
}

// Improvement loop

export const useProposal = (id: string, enabled: boolean) =>
  useQuery({ queryKey: keys.proposal(id), queryFn: () => api<ProposalResponse>(`/api/sessions/${id}/proposal`), enabled });

export const useCodebookChanges = () =>
  useQuery({ queryKey: keys.codebookChanges, queryFn: () => api<CodebookChange[]>("/api/codebook/changes") });

export function useRetryProposal(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => postJson<{ status: string }>(`/api/sessions/${id}/proposal`, {}),
    onSuccess: () => refreshSession(qc, id),
  });
}

export type Decisions = Record<string, { accept: boolean; new_text?: string | null }>;

/** Writes codebook.md: everything showing a codebook version is refetched. */
export function useApplyProposal(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (decisions: Decisions) => postJson<{ version: string }>(`/api/sessions/${id}/proposal/apply`, { decisions }),
    onSuccess: () => Promise.all([refreshSession(qc, id), qc.invalidateQueries({ queryKey: keys.codebook })]),
  });
}

export function useDeclineProposal(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => postJson<{ status: string }>(`/api/sessions/${id}/proposal/decline`, {}),
    onSuccess: () => refreshSession(qc, id),
  });
}
