import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { Report } from '../lib/workflows';

export type SessionMetadata = {id:string;target_role:string;interview_type:string;difficulty:string};
export default function ReportComparison({reports,sessions}:{reports:Report[];sessions:SessionMetadata[]}) {
  const [selected,setSelected] = useState<string[]>([]);
  const [role,setRole] = useState('');
  const [difficulty,setDifficulty] = useState('');
  const [type,setType] = useState('');
  const metadata = new Map(sessions.map(s=>[s.id,s]));
  const visible = reports.filter(r=>{const s=metadata.get(r.session_id);return (!role||s?.target_role===role)&&(!difficulty||s?.difficulty===difficulty)&&(!type||s?.interview_type===type);});
  const compared = visible.filter(r=>selected.includes(r.id));
  function toggle(id:string) {setSelected(old=>old.includes(id)?old.filter(v=>v!==id):old.length<3?[...old,id]:old);}
  function filter(setter:(v:string)=>void,value:string) {setter(value);setSelected([]);}
  return <section className="card"><h2>Compare practice reports</h2><p className="interview-help">Select up to three reports. Match role, type and difficulty before comparing; scores support coaching and are not a candidate ranking.</p>
    <div className="form-grid"><label className="field">Role<select value={role} onChange={e=>filter(setRole,e.target.value)}><option value="">All roles</option>{[...new Set(sessions.map(s=>s.target_role))].map(v=><option key={v}>{v}</option>)}</select></label><label className="field">Difficulty<select value={difficulty} onChange={e=>filter(setDifficulty,e.target.value)}><option value="">All difficulties</option>{[...new Set(sessions.map(s=>s.difficulty))].map(v=><option key={v}>{v}</option>)}</select></label><label className="field">Type<select value={type} onChange={e=>filter(setType,e.target.value)}><option value="">All types</option>{[...new Set(sessions.map(s=>s.interview_type))].map(v=><option key={v}>{v}</option>)}</select></label></div>
    {!visible.length&&<p>No matching reports.</p>}
    <div className="comparison-options">{visible.map(r=><label className="checkbox-row" key={r.id}><input type="checkbox" checked={selected.includes(r.id)} disabled={!selected.includes(r.id)&&selected.length>=3} onChange={()=>toggle(r.id)}/><span>{metadata.get(r.session_id)?.target_role||'Interview'} · {metadata.get(r.session_id)?.difficulty||'Unknown difficulty'} · Candidate {r.user_id.slice(0,8)} · {new Date(r.created_at).toLocaleDateString()} · {r.score}/100</span></label>)}</div>
    <div className="comparison-grid">{compared.map(r=><article key={r.id}><h3>Candidate {r.user_id.slice(0,8)}</h3><p>{metadata.get(r.session_id)?.target_role} · {metadata.get(r.session_id)?.interview_type} · {metadata.get(r.session_id)?.difficulty}</p><strong className="score-badge">{r.score}/100</strong>{(['communication','relevance','organization'] as const).map(key=><p key={key}>{key}: <strong>{r.report[key]}/100</strong></p>)}<p>{r.report.summary}</p><h4>Next practice</h4><ul>{r.report.improvements.map((v,i)=><li key={i}>{v}</li>)}</ul><Link className="subtle-link" to={`/reports/${r.id}`}>Read evidence and feedback</Link></article>)}</div>
  </section>;
}
