import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import { apiError } from '../lib/workflows';
import { Button, Notice } from './ui';

type Analysis = { summary: string; skills: string[]; technologies: string[]; experience: {role:string;organization:string;dates:string;evidence:string}[]; education: {qualification:string;institution:string;dates:string}[]; improvements: string[] };
export default function ResumeIntelligence() {
  const [analysis, setAnalysis] = useState<Analysis|null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [consent, setConsent] = useState(false);
  const navigate = useNavigate();
  useEffect(() => {
    const controller = new AbortController();
    api.get('/api/resume/intelligence', {signal:controller.signal}).then(r => setAnalysis(r.data?.analysis ?? null)).catch(e => { if (!controller.signal.aborted) setError(apiError(e)); });
    return () => controller.abort();
  }, []);
  async function analyze() {
    if (!consent || busy) return;
    setBusy(true); setError('');
    try { const r = await api.post('/api/resume/intelligence', {}, {timeout:140000}); setAnalysis(r.data.analysis); }
    catch(e) {setError(apiError(e));} finally {setBusy(false);}
  }
  function prepare() {
    if (!analysis) return;
    const context = [analysis.summary, `Skills: ${analysis.skills.join(', ')}`, ...analysis.experience.map(e => `${e.role} at ${e.organization}: ${e.evidence}`)].join('\n').slice(0,6000);
    navigate('/interview', {state:{resumeContext:context}});
  }
  return <section className="card"><h2>Resume insights</h2><p className="interview-help">Extract your experience, education and technologies, then review the context used for interview questions. AI extraction can make mistakes.</p><Notice>{error}</Notice>
    {!analysis && <><label className="checkbox-row"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>I agree to send extracted resume text to Gemini for analysis and save the result privately in my account.</label><Button busy={busy} disabled={!consent} onClick={()=>void analyze()}>Analyze resume</Button></>}
    {analysis && <div className="resume-insights"><p>{analysis.summary}</p><h3>Skills and technologies</h3><p>{[...new Set([...analysis.skills,...analysis.technologies])].join(' · ') || 'None identified.'}</p><h3>Experience</h3>{analysis.experience.length ? analysis.experience.map((e,i)=><article key={i}><strong>{e.role} · {e.organization}</strong><p>{e.dates}</p><blockquote>{e.evidence}</blockquote></article>):<p>No explicit experience identified.</p>}<h3>Education</h3>{analysis.education.length ? analysis.education.map((e,i)=><p key={i}>{e.qualification} · {e.institution} · {e.dates}</p>):<p>No education identified.</p>}<h3>Suggested improvements</h3><ul>{analysis.improvements.map(i=><li key={i}>{i}</li>)}</ul><Button onClick={prepare}>Review interview context</Button><p className="interview-help">You can edit or remove the extracted context before generating questions.</p></div>}
  </section>;
}
