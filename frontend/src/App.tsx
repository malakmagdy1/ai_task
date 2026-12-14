import { useCallback, useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react';
import {
    ArrowRight, ArrowUp, Bot, Check, ChevronDown, CircleAlert, FilePlus2, FileText,
    FolderOpen, LoaderCircle, Menu, MessageSquare, Moon, Paperclip, Plus,
    RefreshCcw, Sparkles, Sun, UserRound, X,
} from 'lucide-react';
import { api } from './api';
import SourceCards from './components/SourceCards';
import type { ConversationSummary, DocumentRecord, Message } from './types';

const prettyDate = (value: string): string => {
    const parsed = new Date(value.endsWith('Z') ? value : `${value.replace(' ', 'T')}Z`);
    return Number.isNaN(parsed.valueOf()) ? value : parsed.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
};

type Theme = 'dark' | 'light';
function getInitialTheme(): Theme {
    try { return localStorage.getItem('atlas-theme') === 'light' ? 'light' : 'dark'; }
    catch { return 'dark'; }
}

export default function App() {
    const [theme, setTheme] = useState<Theme>(getInitialTheme);
    const [conversationId, setConversationId] = useState<string | null>(null);
    const [conversations, setConversations] = useState<ConversationSummary[]>([]);
    const [documents, setDocuments] = useState<DocumentRecord[]>([]);
    const [unassigned, setUnassigned] = useState<DocumentRecord[]>([]);
    const [messages, setMessages] = useState<Message[]>([]);
    const [question, setQuestion] = useState('');
    const [online, setOnline] = useState<boolean | null>(null);
    const [busy, setBusy] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [sidebarOpen, setSidebarOpen] = useState(false);
    const [attachOpen, setAttachOpen] = useState(false);
    const filePicker = useRef<HTMLInputElement>(null);
    const bottom = useRef<HTMLDivElement>(null);
    const inFlight = useRef(false);
    const viewToken = useRef(0);
    const selectedId = useRef<string | null>(null);
    const hasDocs = documents.some(d => d.status === 'ready');

    useEffect(() => {
        document.documentElement.dataset.theme = theme;
        try { localStorage.setItem('atlas-theme', theme); } catch { /* optional preference */ }
    }, [theme]);

    useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, busy]);

    const refreshChats = useCallback(async () => setConversations(await api.conversations()), []);
    const refreshUnassigned = useCallback(async () => setUnassigned(await api.unassignedDocuments()), []);
    const refreshDocuments = useCallback(async (id: string) => {
        const list = await api.documents(id);
        if (selectedId.current === id) setDocuments(list);
    }, []);

    useEffect(() => {
        let active = true;
        void Promise.all([api.health(), api.conversations(), api.unassignedDocuments()])
            .then(([, chats, oldDocs]) => {
                if (!active) return;
                setOnline(true); setConversations(chats); setUnassigned(oldDocs);
            })
            .catch((e: unknown) => { if (active) { setOnline(false); setError((e as Error).message); } });
        return () => { active = false; };
    }, []);

    const newChat = () => {
        if (inFlight.current || uploading) return;
        viewToken.current++;
        selectedId.current = null;
        setConversationId(null); setDocuments([]); setMessages([]);
        setQuestion(''); setError(null); setAttachOpen(false); setSidebarOpen(false);
    };

    const openChat = async (id: string) => {
        if (inFlight.current || uploading) return;
        const token = ++viewToken.current;
        selectedId.current = id;
        setConversationId(id); setAttachOpen(false); setSidebarOpen(false); setError(null);
        try {
            const [chat, docs] = await Promise.all([api.conversation(id), api.documents(id)]);
            if (token === viewToken.current) { setMessages(chat.messages); setDocuments(docs); }
        } catch (e) { if (token === viewToken.current) setError((e as Error).message); }
    };

    const ensureChat = async () => {
        if (selectedId.current) return selectedId.current;
        const created = await api.createConversation();
        selectedId.current = created.id;
        setConversationId(created.id);
        await refreshChats();
        return created.id;
    };

    const upload = async (event: ChangeEvent<HTMLInputElement>) => {
        const file = event.target.files?.[0];
        event.target.value = '';
        if (!file || inFlight.current || uploading) return;
        if (!file.name.toLowerCase().endsWith('.pdf')) { setError('Please choose a PDF file.'); return; }
        setUploading(true); setAttachOpen(false); setError(null);
        try {
            const id = await ensureChat();
            await api.upload(id, file);
            await Promise.all([refreshDocuments(id), refreshUnassigned(), refreshChats()]);
        } catch (e) { setError((e as Error).message); }
        finally { setUploading(false); }
    };

    const attachPrevious = async (documentId: string) => {
        if (uploading || busy) return;
        setUploading(true); setError(null);
        try {
            const id = await ensureChat();
            await api.attachExisting(id, documentId);
            await Promise.all([refreshDocuments(id), refreshUnassigned()]);
            setAttachOpen(false);
        } catch (e) { setError((e as Error).message); }
        finally { setUploading(false); }
    };

    const detach = async (document: DocumentRecord) => {
        const id = selectedId.current;
        if (!id || !window.confirm(`Remove “${document.filename}” from this conversation?`)) return;
        setError(null);
        try {
            await api.detach(id, document.id);
            await Promise.all([refreshDocuments(id), refreshUnassigned()]);
        } catch (e) { setError((e as Error).message); }
    };

    const send = async (event?: FormEvent, suggestion?: string) => {
        event?.preventDefault();
        const text = (suggestion ?? question).trim();
        if (!text || inFlight.current || uploading) return;
        inFlight.current = true;
        const token = viewToken.current;
        let id: string | null = selectedId.current;
        setBusy(true); setError(null); setQuestion('');
        setMessages(current => [...current, { role: 'user', content: text, sources: [] }]);
        try {
            id = await ensureChat();
            const result = await api.chat(id, text);
            if (token === viewToken.current) {
                setMessages(current => [...current, { role: 'assistant', content: result.answer, sources: result.sources }]);
            }
            await refreshChats();
        } catch (e) {
            if (token === viewToken.current) {
                setError((e as Error).message);
                try {
                    if (!id) throw new Error('No conversation created');
                    const latest = await api.conversation(id);
                    setMessages(latest.messages);
                    if (!latest.messages.some(m => m.role === 'user' && m.content === text)) setQuestion(text);
                } catch { setMessages(current => current.slice(0, -1)); setQuestion(text); }
            }
        } finally { inFlight.current = false; setBusy(false); }
    };

    return (
        <div className="app-shell atlas-v3" data-theme={theme}>
            <aside className={`sidebar ${sidebarOpen ? 'is-open' : ''}`}>
                <div className="brand">
                    <div className="brand-mark"><Sparkles size={21} /></div>
                    <div className="brand-copy"><div className="brand-title">atlas<span>.</span></div><div className="brand-subtitle">YOUR DOCUMENT CO-PILOT</div></div>
                    <button className="icon-btn mobile-close" onClick={() => setSidebarOpen(false)} aria-label="Close menu"><X size={18} /></button>
                </div>
                <button className="new-chat" type="button" disabled={busy || uploading} onClick={newChat}><Plus size={18} /> New chat <ArrowRight className="new-chat-arrow" size={17} /></button>
                <section className="side-section history">
                    <div className="section-heading"><span>Chats</span><span className="heading-count">{conversations.length}</span></div>
                    <div className="chat-history">
                        {conversations.map((chat, i) => <button key={chat.id} type="button" disabled={busy || uploading}
                            onClick={() => void openChat(chat.id)} className={`history-entry ${conversationId === chat.id ? 'active' : ''}`}>
                            <MessageSquare size={16} /><span className="history-title">Chat {conversations.length - i}<small>{prettyDate(chat.created_at)} · {chat.messages} messages</small></span>
                        </button>)}
                        {!conversations.length && <p className="empty-history">Your conversations will appear here.</p>}
                    </div>
                </section>
                <div className="sidebar-footer"><div className="status"><span className={`status-dot ${online ? 'connected' : 'disconnected'}`} /><span>{online === null ? 'Connecting…' : online ? 'Connected' : 'Disconnected'}</span><button type="button" className="icon-btn" title="Check connection" aria-label="Check connection" onClick={() => void api.health().then(() => setOnline(true)).catch(() => setOnline(false))}><RefreshCcw size={15} /></button></div></div>
            </aside>
            <div className="main-panel">
                <div className="ambient ambient-one" /><div className="ambient ambient-two" />
                <header className="topbar">
                    <button type="button" className="icon-btn menu-toggle" onClick={() => setSidebarOpen(true)} aria-label="Open menu"><Menu size={20} /></button>
                    <div className="top-title"><span className="top-label">Atlas</span><span className="top-separator">/</span><strong>{conversationId ? 'Your chat' : 'New chat'}</strong></div>
                    <button className="theme-toggle" type="button" title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`} aria-label="Toggle dark mode" onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}>
                        {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}<span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
                    </button>
                </header>
                {error && <div className="error-banner" role="alert"><CircleAlert size={17} /><span>{error}</span><button aria-label="Dismiss error" onClick={() => setError(null)}><X size={16} /></button></div>}
                <main className={`chat-content ${messages.length ? 'has-messages' : ''}`}>
                    {!messages.length ? (
                        <div className="welcome">
                            <div className="hero-art" aria-hidden="true"><div className="hero-halo hero-halo-one" /><div className="hero-halo hero-halo-two" /><div className="hero-orb"><Sparkles size={37} /></div><span className="hero-spark hero-spark-one">✦</span></div>
                            <div className="eyebrow">YOUR INTELLIGENT DOCUMENT SPACE</div>
                            <h1>Everything makes <span className="gradient-text">sense.</span></h1>
                            <p className="welcome-description">Ask Atlas anything. Attach a PDF for grounded answers, summaries, and recommendations.</p>
                            <div className="feature-strip">
                                <div className="feature-card"><FolderOpen size={21} /><strong>Attach a PDF</strong><span>Optional: each chat has its own files.</span></div>
                                <div className="feature-card"><MessageSquare size={21} /><strong>Ask naturally</strong><span>Chat normally, even without a PDF.</span></div>
                                <div className="feature-card"><FileText size={21} /><strong>Check sources</strong><span>See the document and page.</span></div>
                            </div>
                            {hasDocs && <div className="suggestions"><span>TRY ASKING</span><div className="suggestion-items"><button onClick={() => void send(undefined, 'Summarize the main points of this document')}>Summarize my PDF <ArrowUp size={14} /></button><button onClick={() => void send(undefined, 'What improvements or recommendations would you suggest based on this document?')}>Recommendations <ArrowUp size={14} /></button></div></div>}
                        </div>
                    ) : (
                        <div className="messages" aria-live="polite">
                            {messages.map((m, index) => <div className={`message ${m.role}`} key={m.id ?? `${m.role}-${index}`}>
                                <div className="message-avatar">{m.role === 'user' ? <UserRound size={19} /> : <Bot size={20} />}</div>
                                <div className="message-body"><div className="message-author">{m.role === 'user' ? 'You' : 'Atlas AI'}</div>
                                    <div className="message-bubble"><div className="message-text" dir="auto">{m.content}</div>{m.role === 'assistant' && <SourceCards sources={m.sources} />}</div>
                                </div>
                            </div>)}
                            {busy && <div className="message assistant"><div className="message-avatar"><Bot size={20} /></div><div className="message-body"><div className="message-author">Atlas AI</div><div className="message-bubble"><div className="typing" role="status" aria-label="Atlas is generating a response"><span /><span /><span /></div></div></div></div>}
                            <div ref={bottom} />
                        </div>
                    )}
                </main>
                <footer className="composer-area">
                    {documents.length > 0 && <div className="attached-docs" aria-label="PDFs in this chat">{documents.map(doc => <span className="pdf-chip" key={doc.id} title={doc.filename}><FileText size={14} /><span>{doc.filename}</span><button disabled={busy || uploading} aria-label={`Remove ${doc.filename} from this chat`} title="Remove from chat" type="button" onClick={() => void detach(doc)}><X size={13} /></button></span>)}</div>}
                    <form className="composer" onSubmit={e => void send(e)}>
                        <div className="composer-main"><textarea rows={2} aria-label="Ask about your documents" value={question} disabled={busy || uploading} onChange={e => setQuestion(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send(); } }} placeholder={hasDocs ? 'Ask about this PDF, request a summary or recommendations…' : 'Ask anything, or attach a PDF…'} /></div>
                        <div className="composer-toolbar">
                            <div className="attach-wrapper">
                                <button className="attach-trigger" type="button" disabled={busy || uploading} aria-label="Attach PDF" aria-expanded={attachOpen} onClick={() => setAttachOpen(v => !v)}><Plus size={18} /><span>Attach PDF</span><ChevronDown size={14} /></button>
                                {attachOpen && <div className="attach-menu">
                                    <button type="button" onClick={() => filePicker.current?.click()}><FilePlus2 size={17} /> Upload PDF from device</button>
                                    {unassigned.length > 0 && <div className="menu-previous"><span>Previously uploaded</span>{unassigned.map(doc => <button type="button" key={doc.id} title={doc.filename} onClick={() => void attachPrevious(doc.id)}><Paperclip size={15} /><span>{doc.filename}</span><Check size={13} /></button>)}</div>}
                                </div>}
                            </div>
                            <span className="composer-shortcut">Enter to send · Shift + Enter for new line</span>
                            <button className="send-btn" type="submit" aria-label="Send message" disabled={busy || uploading || !question.trim()}>{busy ? <LoaderCircle className="spin" size={18} /> : <ArrowUp size={20} />}</button>
                        </div>
                    </form>
                    <input ref={filePicker} type="file" accept=".pdf,application/pdf" hidden aria-label="Choose PDF" onChange={upload} />
                </footer>
            </div>
            {sidebarOpen && <div className="backdrop" onClick={() => setSidebarOpen(false)} />}
        </div>
    );
}
