export type DocumentRecord = { id: string; filename: string; status: string; pages: number; error: string | null; created_at: string };
export type Source = { chunk_id: string; document_id: string; filename: string; page: number; snippet: string; distance: number | null };
export type Message = { id?: string; role: 'user' | 'assistant'; content: string; sources: Source[]; created_at?: string };
export type ConversationSummary = { id: string; created_at: string; messages: number };
export type Conversation = { id: string; messages: Message[] };
export type ChatResponse = { answer: string; sources: Source[]; conversation_id: string };
