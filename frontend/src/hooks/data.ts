import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, type Intent } from '../api/client';

export const keys = {
  status: ['status'] as const,
  intents: ['intents'] as const,
  intent: (id: string) => ['intent', id] as const,
};

export function useStatus() {
  return useQuery({ queryKey: keys.status, queryFn: api.status, staleTime: 30_000 });
}

export function useIntents() {
  return useQuery({ queryKey: keys.intents, queryFn: api.intents });
}

export function useIntent(id: string | undefined) {
  return useQuery({ queryKey: keys.intent(id ?? ''), queryFn: () => api.intent(id!), enabled: !!id });
}

/** Mutation that writes the returned intent straight into the cache. */
export function useIntentAction<A>(fn: (arg: A) => Promise<Intent>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (intent) => {
      qc.setQueryData(keys.intent(intent.id), intent);
      qc.invalidateQueries({ queryKey: keys.intents });
    },
  });
}

/** The demo clock: the server's time, including any fast-forward, ticking locally. */
export function useNow(): Date {
  const { data: status, dataUpdatedAt } = useStatus();
  const [tick, setTick] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setTick(Date.now()), 30_000);
    return () => clearInterval(t);
  }, []);
  return useMemo(() => {
    if (!status) return new Date(tick);
    return new Date(new Date(status.now).getTime() + (tick - dataUpdatedAt));
  }, [status, dataUpdatedAt, tick]);
}

/** Subscribes to the server's event stream and refreshes whatever changed. */
export function useLiveUpdates() {
  const qc = useQueryClient();
  const [connected, setConnected] = useState(false);
  useEffect(() => {
    const source = new EventSource('/api/stream');
    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);
    source.onmessage = (msg) => {
      try {
        const event = JSON.parse(msg.data) as { type: string; intent_id?: string };
        if (event.type === 'intent.updated' && event.intent_id) {
          qc.invalidateQueries({ queryKey: keys.intent(event.intent_id) });
          qc.invalidateQueries({ queryKey: keys.intents });
        } else {
          qc.invalidateQueries();
        }
      } catch {
        /* ignore malformed messages */
      }
    };
    return () => source.close();
  }, [qc]);
  return connected;
}
