import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, postJson } from "./client";
import type { Behavior, Health, ReviewExport, ReviewResponse, RunEvent, Sample, Session, Step } from "./types";

const keys = {
  health: ["health"] as const,
  behaviors: ["behaviors"] as const,
  samples: ["samples"] as const,
  session: (id: string) => ["session", id] as const,
};

export const useHealth = () =>
  useQuery({ queryKey: keys.health, queryFn: () => api<Health>("/api/health"), refetchInterval: 30_000 });

export function useBehaviors() {
  const query = useQuery({ queryKey: keys.behaviors, queryFn: () => api<Behavior[]>("/api/behaviors"), staleTime: Infinity });
  const list = query.data ?? [];
  return { ...query, list, byId: new Map(list.map((b) => [b.id, b])) };
}

export const useSamples = () =>
  useQuery({ queryKey: keys.samples, queryFn: () => api<Sample[]>("/api/samples"), staleTime: Infinity });

export const useSession = (id: string) =>
  useQuery({ queryKey: keys.session(id), queryFn: () => api<Session>(`/api/sessions/${id}`) });

/** Create a session and start Run 1 right away. Resolves to the new id even if the run could not start. */
export const useCreateSession = () =>
  useMutation({
    mutationFn: async (form: FormData) => {
      const { id } = await api<{ id: string }>("/api/sessions", { method: "POST", body: form });
      await postJson(`/api/sessions/${id}/run`, {}).catch(() => undefined); // the session page offers Start again
      return id;
    },
  });

export function useRunSession(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => postJson<{ status: string }>(`/api/sessions/${id}/run`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.session(id) }),
  });
}

export function useSubmitReview(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ReviewExport) => postJson<ReviewResponse>(`/api/sessions/${id}/review`, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.session(id) }),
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
          void qc.invalidateQueries({ queryKey: keys.session(id) });
      }
    };
    return () => source.close();
  }, [id, generation, qc]);
  return live;
}
