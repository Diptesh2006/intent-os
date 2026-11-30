import type { components } from './schema';

type Schemas = components['schemas'];
export type Intent = Schemas['IntentOut'];
export type CompiledIntent = Schemas['CompiledIntent'];
export type Evidence = Schemas['EvidenceOut'];
export type ProofCheck = Schemas['ProofCheckOut'];
export type TimelineEvent = Schemas['TimelineEventOut'];
export type State = Intent['state'];
export type Location = Schemas['Location'];

export interface ProviderStatus {
  ai_provider: 'nrouter' | 'offline';
  configured: boolean;
  model: string | null;
  vision_model: string | null;
  transcription: boolean;
  authority: string;
  demo_mode: boolean;
  profile_name: string;
  city: string;
  clock_offset_hours: number;
  now: string;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const isForm = init.body instanceof FormData;
  const res = await fetch('/api' + path, {
    ...init,
    headers: isForm || !init.body ? init.headers : { 'Content-Type': 'application/json', ...init.headers },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: 'POST', body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body) });

export const api = {
  status: () => request<ProviderStatus>('/provider-status'),
  intents: () => request<Intent[]>('/intents'),
  intent: (id: string) => request<Intent>(`/intents/${id}`),
  compile: (transcript: string) => post<CompiledIntent>('/intents/compile', { transcript }),
  create: (transcript: string, structured_intent: CompiledIntent) => post<Intent>('/intents', { transcript, structured_intent }),
  clarify: (id: string, body: { landmark?: string; address?: string; latitude?: number; longitude?: number }) =>
    post<Intent>(`/intents/${id}/clarify`, body),
  approve: (id: string) => post<Intent>(`/intents/${id}/approve`),
  execute: (id: string) => post<Intent>(`/intents/${id}/execute`),
  verify: (id: string, confirmed: boolean) => post<Intent>(`/intents/${id}/verify?confirmed=${confirmed}`),
  followUp: (id: string) => post<Intent>(`/intents/${id}/follow-up`),
  pause: (id: string) => post<Intent>(`/intents/${id}/pause`),
  resume: (id: string) => post<Intent>(`/intents/${id}/resume`),
  cancel: (id: string) => post<Intent>(`/intents/${id}/cancel`),
  uploadEvidence: (id: string, file: Blob, evidenceType: string, fileName = 'photo.jpg') => {
    const form = new FormData();
    form.append('file', file, (file as File).name ?? fileName);
    return post<Intent>(`/intents/${id}/evidence?evidence_type=${encodeURIComponent(evidenceType)}`, form);
  },
  transcribe: (audio: Blob) => {
    const form = new FormData();
    form.append('file', audio, 'recording.webm');
    return post<{ text: string }>('/voice/transcribe', form);
  },
  authorityEvent: (id: string, eventName: string) =>
    post<Intent>(`/demo/authority-events?intent_id=${id}&event_name=${eventName}`),
  fastForward: (hours: number) =>
    post<{ clock_offset_hours: number; escalated: string[] }>(`/demo/fast-forward?hours=${hours}`),
  reset: () => post<Intent>('/demo/reset'),
};
