import { useCallback, useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react';
import { ArrowUp, BookOpen, Check, ChevronDown, CircleAlert, Clock3, FileText, FolderOpen, LoaderCircle, Menu, MessageSquare, Plus, RefreshCcw, ShieldCheck, Sparkles, Trash2, UploadCloud, X } from 'lucide-react';
import { api } from './api';
import type { ConversationSummary, DocumentRecord, Message, Source } from './types';

function relativeDate(s: string) {
  const date = new Date(s.endsWith('Z') ? s : `${s.replace(' ', 'T')}Z`);
  return Number.isNaN(date.valueOf()) ? s : date.toLocaleDateString(undefined, {month:'short', day:'numeric'});
}
function SourceCards({sources}: {sources: Source[]}) {
  const [expanded, setExpanded] = useState(false);
  if (!sources.length) return null;
  return <div className="source-area">
    <button className="source-toggle" onClick={() => setExpanded(!expanded)} type="button"><BookOpen size={14}/> {sources.length} source{sources.length !== 1 && 's'} <ChevronDown size={13} className={expanded ? 'rotated':''}/></button>
    {expanded && <div className="source-list">{sources.map(s => <div className="source-card" key={s.chunk_id}><div className="source-title"><FileText size={14}/><span title={s.filename}>{s.filename}</span><b>p. {s.page}</b></div><p>{s.snippet}</p></div>)}</div>}
  </div>;
}
export default function App() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState('');
  const [online, setOnline] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const inFlight = useRef(false);
  const loaded = useRef(false);
  const hasDocs = documents.some(d=>d.status==='ready');
  const refresh = useCallback(async () => {
    try {
      const [docs, conv] = await Promise.all([api.documents(), api.conversations()]);
      setDocuments(docs); setConversations(conv); setOnline(true);
      setError(null);
    } catch (e) { setOnline(false); setError((e as Error).message); }
  }, []);
  useEffect(() => { if (loaded.current) return; loaded.current = true; void refresh(); }, [refresh]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, busy]);
  const newChat = () => { setConversationId(null); setMessages([]); setError(null); setSidebarOpen(false); };
  const openConversation = async (id: string) => {
    if (busy) return;
    try { setError(null); const data = await api.conversation(id); setConversationId(id); setMessages(data.messages); setSidebarOpen(false); }
    catch(e) { setError((e as Error).message); }
  };
  const upload = async (event: ChangeEvent<HTMLInputElement>) => {
    const selected = event.target.files?.[0]; if (!selected) return;
    event.target.value = '';
    setUploading(true); setError(null);
    try { await api.upload(selected); await refresh(); }
    catch(e) { setError((e as Error).message); await refresh(); }
    finally { setUploading(false); }
  };
  const deleteDocument = async (id: string, name: string) => {
    if (!window.confirm(`Delete “${name}” and its indexed content?`)) return;
    try { setError(null); await api.deleteDocument(id); await refresh(); }
    catch(e) { setError((e as Error).message); }
  };
  const send = async (event?: FormEvent, suggested?: string) => {
    event?.preventDefault();
    const content = (suggested ?? question).trim();
    if (!content || inFlight.current || !hasDocs) return;
    inFlight.current = true; setBusy(true); setError(null); setQuestion('');
    setMessages(m => [...m, {role:'user', content, sources:[]}]);
    try {
      let id = conversationId;
      if (!id) { const result = await api.createConversation(); id = result.id; setConversationId(id); }
      const answer = await api.chat(id, content);
      setMessages(m => [...m, {role:'assistant', content:answer.answer, sources:answer.sources}]);
      const conv = await api.conversations(); setConversations(conv);
    } catch(e) {
      setError((e as Error).message);
      setMessages(m => m.slice(0, -1));
      setQuestion(content);
    } finally { setBusy(false); inFlight.current = false; }
  };
  return <div className="app-shell">
    <aside className={`sidebar ${sidebarOpen?'is-open':''}`}>
      <div className="brand"><div className="brand-mark"><Sparkles size={20}/></div><div><div className="brand-title">atlas<span>.</span></div><div className="brand-subtitle">DOCUMENT INTELLIGENCE</div></div><button className="mobile-close icon-btn" onClick={()=>setSidebarOpen(false)} aria-label="Close menu"><X size={18}/></button></div>
      <button className="new-chat" type="button" onClick={newChat}><Plus size={18}/> New conversation</button>
      <section className="side-section"><div className="section-heading"><span>YOUR DOCUMENTS</span><span>{documents.length}</span></div>
      <button className="upload-zone" disabled={uploading} onClick={()=>fileInput.current?.click()} type="button"><span className="upload-icon">{uploading?<LoaderCircle className="spin" size={23}/>:<UploadCloud size={23}/>}</span><span><strong>{uploading?'Indexing document...':'Upload a PDF'}</strong><small>{uploading?'This can take a minute':'PDF files · up to 15 MB'}</small></span></button>
      <input ref={fileInput} onChange={upload} type="file" accept=".pdf,application/pdf" hidden aria-label="Choose PDF"/>
      <div className="doc-list">{documents.map(doc=><div className="doc-item" key={doc.id}><span className="doc-icon"><FileText size={17}/></span><div className="doc-details"><span title={doc.filename}>{doc.filename}</span><small className={doc.status==='ready'?'ready':'warning'}>{doc.status==='ready'?<><Check size={11}/> {doc.pages} pages · Ready</>:<><CircleAlert size={11}/> {doc.status}</>}</small></div><button className="icon-btn delete-btn" type="button" title={`Delete ${doc.filename}`} onClick={()=>deleteDocument(doc.id,doc.filename)}><Trash2 size={15}/></button></div>)}</div>
      </section>
      <section className="side-section history"><div className="section-heading"><span>RECENT CHATS</span><Clock3 size={14}/></div>
      <div className="chat-history">{conversations.map(c=><button type="button" key={c.id} onClick={()=>openConversation(c.id)} className={`history-entry ${c.id===conversationId?'active':''}`}><MessageSquare size={16}/><span>Conversation · {relativeDate(c.created_at)}</span></button>)}{!conversations.length&&<p className="empty-history">Your conversations will appear here.</p>}</div></section>
      <div className="sidebar-footer"><div className="status"><span className={`status-dot ${online===true?'connected':'disconnected'}`}/>{online===true?'Local backend connected':online===null?'Checking backend...':'Backend disconnected'}<button type="button" className="icon-btn" aria-label="Retry connection" onClick={()=>void refresh()}><RefreshCcw size={14}/></button></div><div className="privacy"><ShieldCheck size={15}/> Documents indexed locally</div></div>
    </aside>
    <div className="main-panel"><header className="topbar"><button className="icon-btn menu-toggle" aria-label="Open menu" onClick={()=>setSidebarOpen(true)}><Menu size={21}/></button><div className="top-title"><span className="top-label">Workspace</span><span className="top-separator">/</span><strong>{conversationId?'Conversation':'New conversation'}</strong></div><div className="top-pill"><span className="top-pill-dot"/> RAG enabled</div></header>
    {error&&<div role="alert" className="error-banner"><CircleAlert size={18}/><span>{error}</span><button type="button" onClick={()=>setError(null)} aria-label="Dismiss error"><X size={17}/></button></div>}
    <main className={`chat-content ${messages.length?'has-messages':''}`}>
    {!messages.length?<div className="welcome"><div className="welcome-icon"><Sparkles size={26}/></div><div className="eyebrow">YOUR DOCUMENTS, DECODED</div><h1>Knowledge at your <em>fingertips.</em></h1><p>Upload your PDFs, ask anything, and get grounded answers with real source references. No guesswork, just insights.</p><div className="welcome-cards"><div className="feature-card"><div className="feature-symbol"><FolderOpen size={19}/></div><strong>Upload documents</strong><span>Add your PDFs to build your personal knowledge base.</span></div><div className="feature-card"><div className="feature-symbol"><MessageSquare size={19}/></div><strong>Ask naturally</strong><span>Have a conversation, including follow-up questions.</span></div><div className="feature-card"><div className="feature-symbol"><BookOpen size={19}/></div><strong>Verify every answer</strong><span>Explore supporting text and original page numbers.</span></div></div>{hasDocs&&<div className="suggestions"><span>TRY ASKING</span>{['Summarize the main points of my documents','What are the key policies mentioned?'].map(s=><button type="button" key={s} onClick={()=>void send(undefined,s)}>{s} <ArrowUp size={14}/></button>)}</div>}</div>
    :<div className="messages">{messages.map((m,i)=><div className={`message ${m.role}`} key={`${m.role}-${i}`}><div className="message-avatar">{m.role==='assistant'?<Sparkles size={17}/>:<span>Y</span>}</div><div className="message-body"><div className="message-author">{m.role==='assistant'?'Atlas':'You'}</div><div className="message-text" dir="auto">{m.content}</div>{m.role==='assistant'&&<SourceCards sources={m.sources}/>}</div></div>)}{busy&&<div className="message assistant"><div className="message-avatar"><Sparkles size={17}/></div><div className="message-body"><div className="message-author">Atlas</div><div className="typing"><span/><span/><span/></div></div></div>}<div ref={bottom}/></div>}
    </main>
    <footer className="composer-area"><form className="composer" onSubmit={(e)=>void send(e)}><textarea rows={1} value={question} disabled={busy||!hasDocs} onChange={e=>setQuestion(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();void send();}}} placeholder={hasDocs?'Ask anything about your documents...':'Upload a PDF to get started...'} aria-label="Ask about your documents"/><button className="send-btn" aria-label="Send message" title="Send message" type="submit" disabled={!question.trim()||busy||!hasDocs}>{busy?<LoaderCircle className="spin" size={18}/>:<ArrowUp size={19}/>}</button></form><p className="composer-caption">Answers are generated locally with Ollama and may contain errors. Verify against the cited PDF pages.</p></footer>
    </div>{sidebarOpen&&<div className="backdrop" onClick={()=>setSidebarOpen(false)}/>}
  </div>;
}
