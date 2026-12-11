import { useEffect, useRef, useState } from 'react';
import { Mic, Square, Video, Upload, Trash2 } from 'lucide-react';
import { Button, Notice } from './ui';
import { supabase } from '../lib/supabase';
import { api } from '../lib/api';
import { apiError } from '../lib/workflows';
import LiveCoach from './LiveCoach';
import SavedRecording from './SavedRecording';
import { emptyObservations, type Observations } from '../lib/observations';

export default function AnswerRecorder({ userId, sessionId, question, answer, onTranscript, onBusy }: { userId: string; sessionId: string; question: number; answer: string; onTranscript: (text: string) => void; onBusy: (value: boolean) => void }) {
  const observation = useRef<Observations>(emptyObservations());
  const [live, setLive] = useState(false);
  const [monitor, setMonitor] = useState(false);
  const [observed, setObserved] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const mounted = useRef(true);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [preview, setPreview] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const [camera, setCamera] = useState(false);
  const [consent, setConsent] = useState(false);
  const [stored, setStored] = useState(false);
  const [metrics, setMetrics] = useState<{ word_count: number; filler_count: number; words_per_minute: number | null } | null>(null);
  const [transcript, setTranscript] = useState('');
  useEffect(() => { mounted.current=true; return () => { mounted.current=false; if(timer.current) clearInterval(timer.current); if(recorder.current?.state==='recording') recorder.current.stop(); stream.current?.getTracks().forEach(t=>t.stop()); }; }, []);
  useEffect(() => { if (!blob) { setPreview(''); return; } const url=URL.createObjectURL(blob); setPreview(url); return ()=>URL.revokeObjectURL(url); }, [blob]);
  useEffect(() => {
    let active=true;
    supabase?.from('interview_observations').select('observations,answer_snapshot').eq('session_id',sessionId).eq('question_index',question).maybeSingle().then(({data,error})=>{
      if(!active||recorder.current)return;
      if(error){setError(apiError(error));return;}
      if(data){observation.current=data.observations;setObserved(true);setTranscript(data.observations.transcript||'');setSeconds(Math.round(data.observations.duration_seconds||0));setStatus(data.answer_snapshot===answer?'Saved observations restored.':'Saved observations refer to an older answer. Review and save again if appropriate.');}
    });
    return()=>{active=false;};
  },[sessionId,question]);
  function stop() { if(recorder.current?.state==='recording') recorder.current.stop(); }
  async function start() {
    if (!consent) return;
    setBusy(true); onBusy(true); setError(''); setStatus(''); setTranscript(''); setMetrics(null);setObserved(false);observation.current=emptyObservations();
    try {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder==='undefined') throw new Error('Recording is not supported here. Use a recent browser over HTTPS or localhost, or type your answer.');
      const media = await navigator.mediaDevices.getUserMedia({audio:true,video:camera ? {width:640,height:360,frameRate:15}:false});
      if (!mounted.current) { media.getTracks().forEach(t=>t.stop()); return; }
      stream.current=media;
      if(video.current) video.current.srcObject=media;
      const types=camera?['video/webm;codecs=vp8,opus','video/webm','video/mp4']:['audio/webm;codecs=opus','audio/webm','audio/mp4'];
      const mime=types.find(type=>MediaRecorder.isTypeSupported(type));
      if(!mime) throw new Error('No supported recording format. Please type your answer.');
      const instance=new MediaRecorder(media,{mimeType:mime,videoBitsPerSecond:450000,audioBitsPerSecond:64000});
      const chunks:BlobPart[]=[]; let size=0;
      instance.ondataavailable=event=>{if(event.data.size){chunks.push(event.data);size+=event.data.size;if(size>12*1024*1024)stop();}};
      instance.onstop=()=>{if(timer.current)clearInterval(timer.current);media.getTracks().forEach(t=>t.stop());if(mounted.current){setBlob(new Blob(chunks,{type:mime.split(';')[0]}));setRecording(false);setBusy(false);setStored(false);onBusy(false);setStatus('Recording ready. Save it privately before transcribing.');}};
      instance.onerror=()=>{setError('Recording failed. Try again or type your answer.');stop();};
      recorder.current=instance;setSeconds(0);setRecording(true);setBusy(false);setBlob(null);instance.start(1000);
      const began=Date.now();timer.current=setInterval(()=>{const elapsed=Math.floor((Date.now()-began)/1000);setSeconds(elapsed);if(elapsed>=120)stop();},1000);
    } catch(err) {stream.current?.getTracks().forEach(t=>t.stop());setError(apiError(err));setBusy(false);onBusy(false);}
  }
  async function upload() {
    if(!blob||!supabase)return; setBusy(true);onBusy(true);setError('');
    try{const ext=blob.type.includes('mp4')?'mp4':'webm';const {error}=await supabase.storage.from('recordings').upload(`${userId}/${sessionId}/${question}.${ext}`,blob,{upsert:true,contentType:blob.type,cacheControl:'0'});if(error)throw error;setStored(true);setStatus('Saved privately.');}
    catch(err){setError(apiError(err));}finally{setBusy(false);onBusy(false);}
  }
  async function transcribe(){setBusy(true);onBusy(true);setError('');try{const ext=blob?.type.includes('mp4')?'mp4':'webm';const {data}=await api.post(`/api/interviews/${sessionId}/transcribe/${question}?extension=${ext}&seconds=${seconds}`,undefined,{timeout:110000});setTranscript(data.text);observation.current.transcript=data.text;observation.current.transcript_source='gemini';setMetrics(data.metrics);setStatus(data.truncated?'Transcript shortened to 4,000 characters. Review before using.':'Review the transcript before inserting it into your answer.');}catch(err){setError(apiError(err));}finally{setBusy(false);onBusy(false);}}
  async function saveObservations(){
    if(!supabase||!answer.trim()) {setError('Insert or type an answer before saving observations.');return;}
    setBusy(true);onBusy(true);setError('');
    try {const {error}=await supabase.from('interview_observations').upsert({session_id:sessionId,question_index:question,answer_snapshot:answer,observations:observation.current},{onConflict:'session_id,question_index'});if(error)throw error;setStatus('Observations saved. Save your answer before moving on; observations apply only to this exact answer.');}
    catch(err){setError(apiError(err));}finally{setBusy(false);onBusy(false);}
  }
  async function remove(){if(!supabase)return;setBusy(true);onBusy(true);try{const {error}=await supabase.storage.from('recordings').remove([`${userId}/${sessionId}/${question}.webm`,`${userId}/${sessionId}/${question}.mp4`]);if(error)throw error;setBlob(null);setStored(false);setTranscript('');setObserved(false);observation.current=emptyObservations();const removed=await supabase.from('interview_observations').delete().eq('session_id',sessionId).eq('question_index',question);if(removed.error)throw new Error('Recording removed, but saved observations could not be removed. Try again.');setStatus('Recording and observations removed.');}catch(err){setError(apiError(err));}finally{setBusy(false);onBusy(false);}}
  return <section className="recorder-panel"><div className="section-line"><h3>Practice out loud</h3><span className="pill">{recording?'Recording':'Optional'} · {Math.floor(seconds/60)}:{String(seconds%60).padStart(2,'0')} / 2:00</span></div><Notice>{error}</Notice><Notice type="info">{status}</Notice>
    <p className="interview-help">Record audio or video locally. “Save recording” stores it privately. “Transcribe with Google Gemini” sends that recording to Google Gemini. Transcription accepts recordings up to 14 MB. Camera footage is not used to infer emotions, confidence, or attention.</p>
    <div className="recorder-options"><label className="checkbox-row"><input type="checkbox" checked={consent} disabled={recording||busy} onChange={e=>setConsent(e.target.checked)}/>I agree to record and process my response as described above.</label><label className="checkbox-row"><input type="checkbox" checked={camera} disabled={recording||busy} onChange={e=>setCamera(e.target.checked)}/><Video size={16}/> Include camera</label></div>
    <div className="recorder-options"><label className="checkbox-row"><input type="checkbox" checked={live} disabled={recording||busy} onChange={e=>setLive(e.target.checked)}/>Enable live English captions. Your browser may send audio to its speech service. Gemini transcription remains available after recording.</label><label className="checkbox-row"><input type="checkbox" checked={monitor} disabled={recording||busy||!camera} onChange={e=>setMonitor(e.target.checked)}/>Enable local camera monitoring: face visibility and approximate head direction only. No identity, emotion, or confidence inference.</label></div>
    {recording&&<LiveCoach media={stream.current} live={live} camera={camera&&monitor} onSnapshot={value=>{observation.current=value;if(value.transcript)setTranscript(value.transcript);setObserved(true);}} onTranscript={setTranscript}/>}
    {camera&&<video ref={video} autoPlay muted playsInline className="camera-preview" hidden={!recording}/>}
    {!recording&&<SavedRecording userId={userId} sessionId={sessionId} question={question} disabled={busy} onBusy={value=>{setBusy(value);onBusy(value);}} onLoad={file=>{setBlob(file);setStored(true);setStatus('Recording restored. You can play or transcribe it.');}}/>}
    {preview&&(blob?.type.startsWith('video')?<video src={preview} controls className="camera-preview"/>:<audio src={preview} controls/>)}
    <div className="resume-actions">{recording?<Button onClick={stop}><Square size={16}/>Stop</Button>:<Button disabled={busy||!consent} onClick={()=>void start()}><Mic size={16}/>{blob?'Record again':'Start recording'}</Button>}{blob&&!recording&&<><Button className="secondary" disabled={busy} onClick={()=>void upload()}><Upload size={16}/>Save recording</Button>{stored&&<Button disabled={busy} onClick={()=>void transcribe()}>Transcribe with Google Gemini</Button>}<Button className="secondary" disabled={busy} onClick={()=>void remove()}><Trash2 size={16}/>Discard recording</Button></>}</div>
    {observed&&!recording&&<div className="resume-actions"><Button className="secondary" disabled={busy||!answer.trim()} onClick={()=>void saveObservations()}>Save observations for this answer</Button><span className="interview-help">Optional. Save after reviewing and inserting your transcript.</span></div>}
    {metrics&&<p className="interview-help">{metrics.word_count} words · {metrics.filler_count} filler phrases · {metrics.words_per_minute??'—'} words/minute over recording duration. Transcription may omit fillers.</p>}
    {transcript&&<div className="field"><label htmlFor={`transcript-${question}`}>Review transcript</label><textarea id={`transcript-${question}`} value={transcript} maxLength={4000} onChange={e=>setTranscript(e.target.value)}/><Button disabled={busy} onClick={()=>onTranscript(transcript)}>Use transcript as answer</Button></div>}
  </section>;
}
