import { type QueryClient, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, postJson } from "./client";
import type { Behavior, Codebook, Health, ReviewExport, ReviewResponse, RunEvent, Sample, Session, SessionSummary, Step } from "./types";

const keys = {
  health: ["health"] as const,
  behaviors: ["behaviors"] as const,
  samples: ["samples"] as const,
  codebook: ["codebook"] as const,
  sessions: ["sessions"] as const,
  session: (id: string) => ["session", id] as const,
};

/** A session's state changed: refetch it and the sidebar list, whose status badge depends on it. */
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

export const useSamples = () =>
  useQuery({ queryKey: keys.samples, queryFn: () => api<Sample[]>("/api/samples"), staleTime: Infinity });

/** The sidebar list. Polls only while some run is going, so other tabs' runs show up too. */
export const useSessions = () =>
  useQuery({
    queryKey: keys.sessions,
    queryFn: () => api<SessionSummary[]>("/api/sessions"),
    refetchInterval: (q) => (q.state.data?.some((s) => s.run_status === "running") ? 5_000 : false),
  });

export const useSession = (id: string) =>
  useQuery({ queryKey: keys.session(id), queryFn: () => api<Session>(`/api/sessions/${id}`) });

/** Start Run 1 of a new session. A failure here is not fatal: the session page offers Start again. */
async function startRun1(id: string): Promise<string> {
  await postJson(`/api/sessions/${id}/run`, {}).catch(() => undefined);
  return id;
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
    mutationFn: (body: ReviewExport) => postJson<ReviewResponse>(`/api/sessions/${id}/review`, body),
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
