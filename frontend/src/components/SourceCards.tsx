import { useState } from 'react';
import { BookOpen, ChevronDown, FileText } from 'lucide-react';
import type { Source } from '../types';
export default function SourceCards({ sources }: {
    sources: Source[];
}) {
    const [expanded, setExpanded] = useState(false);
    if (!sources.length)
        return null;
    return <div className="source-area">
    <button className="source-toggle" onClick={() => setExpanded(!expanded)} type="button"><BookOpen size={14}/> {sources.length} source{sources.length !== 1 && 's'} <ChevronDown size={13} className={expanded ? 'rotated' : ''}/></button>
    {expanded && <div className="source-list">{sources.map(s => <div className="source-card" key={s.chunk_id}><div className="source-title"><FileText size={14}/><span title={s.filename}>{s.filename}</span><b>p. {s.page}</b></div><p>{s.snippet}</p></div>)}</div>}
  </div>;
}
