import type { Conversation, ConversationSummary, DocumentRecord, ChatResponse } from './types';

const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const controller = new AbortController();
  const timeoutMs = path === '/api/chat' || (options.method === 'POST' && path.endsWith('/documents'))
    ? 240_000 : 30_000;
  const timer = setTimeout(() => controller.abort('timeout'), timeoutMs);
  const abort = () => controller.abort('cancelled');
  options.signal?.addEventListener('abort', abort, { once: true });
  try {
    const response = await fetch(`${API_URL}${path}`, { ...options, signal: controller.signal });
    if (!response.ok) {
      let reason = `Request failed (${response.status})`;
      try {
        const body: unknown = await response.json();
        if (typeof body === 'object' && body !== null && 'detail' in body && typeof body.detail === 'string') {
          reason = body.detail;
        }
      } catch { /* HTTP status is still available. */ }
      throw new Error(reason);
    }
    return await response.json() as T;
  } catch (error) {
    if (controller.signal.reason === 'timeout') {
      throw new Error('The request took too long. Check the backend terminal.');
    }
    if (controller.signal.reason === 'cancelled') throw error;
    if (error instanceof TypeError) {
      throw new Error('Cannot connect to FastAPI on port 8000.');
    }
    throw error;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener('abort', abort);
  }
}

export const api = {
  health: () => request<{ status: string }>('/health'),
  conversations: () => request<ConversationSummary[]>('/api/conversations'),
  createConversation: () => request<{ id: string }>('/api/conversations', { method: 'POST' }),
  conversation: (id: string) => request<Conversation>(`/api/conversations/${encodeURIComponent(id)}`),
  documents: (id: string) => request<DocumentRecord[]>(`/api/conversations/${encodeURIComponent(id)}/documents`),
  unassignedDocuments: () => request<DocumentRecord[]>('/api/unassigned-documents'),
  upload: (id: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<{ id: string; reused: boolean }>(`/api/conversations/${encodeURIComponent(id)}/documents`, {
      method: 'POST', body: form,
    });
  },
  attachExisting: (id: string, documentId: string) => request<{ id: string }>(
    `/api/conversations/${encodeURIComponent(id)}/documents/${encodeURIComponent(documentId)}`,
    { method: 'POST' },
  ),
  detach: (id: string, documentId: string) => request<{ removed: boolean }>(
    `/api/conversations/${encodeURIComponent(id)}/documents/${encodeURIComponent(documentId)}`,
    { method: 'DELETE' },
  ),
  chat: (conversation_id: string, question: string) => request<ChatResponse>('/api/chat', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ conversation_id, question }),
  }),
};
