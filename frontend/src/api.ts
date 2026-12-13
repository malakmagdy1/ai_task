import type { Conversation, ConversationSummary, DocumentRecord, ChatResponse } from './types';

const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';
async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch {
    throw new Error('Cannot connect to the backend. Make sure FastAPI is running on port 8000.');
  }
  if (!response.ok) {
    let reason = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (typeof data.detail === 'string') reason = data.detail;
    } catch { /* use default error */ }
    throw new Error(reason);
  }
  return response.json() as Promise<T>;
}
export const api = {
  health: () => request<{status: string}>('/health'),
  documents: () => request<DocumentRecord[]>('/api/documents'),
  upload: (file: File) => { const form = new FormData(); form.append('file', file); return request<{id: string}>('/api/documents', {method:'POST', body:form}); },
  deleteDocument: (id: string) => request<{deleted:boolean}>(`/api/documents/${encodeURIComponent(id)}`, {method:'DELETE'}),
  conversations: () => request<ConversationSummary[]>('/api/conversations'),
  createConversation: () => request<{id:string}>('/api/conversations', {method:'POST'}),
  conversation: (id: string) => request<Conversation>(`/api/conversations/${encodeURIComponent(id)}`),
  chat: (conversation_id: string, question: string) => request<ChatResponse>('/api/chat', {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({conversation_id, question})
  })
};
