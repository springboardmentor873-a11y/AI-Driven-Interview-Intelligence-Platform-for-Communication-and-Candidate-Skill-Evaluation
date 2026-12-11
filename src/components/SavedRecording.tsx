import { useEffect, useState } from 'react';
import { supabase } from '../lib/supabase';
import { apiError } from '../lib/workflows';
import { Button, Notice } from './ui';

export default function SavedRecording({userId,sessionId,question,onLoad,onBusy,disabled=false}:{userId:string;sessionId:string;question:number;onLoad?:(blob:Blob)=>void;onBusy?:(busy:boolean)=>void;disabled?:boolean}) {
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState('');
  const [error,setError]=useState('');
  const [blob,setBlob]=useState<Blob|null>(null);
  const [url,setUrl]=useState('');
  useEffect(()=>{if(!blob)return;const link=URL.createObjectURL(blob);setUrl(link);return()=>URL.revokeObjectURL(link);},[blob]);
  async function load(){
    if(!supabase||busy)return;setBusy(true);onBusy?.(true);setError('');setMessage('');
    try{
      const folder=`${userId}/${sessionId}`;
      const {data,error}=await supabase.storage.from('recordings').list(folder,{limit:10,search:`${question}.`,sortBy:{column:'updated_at',order:'desc'}});
      if(error)throw error;
      const file=data.find(f=>f.name===`${question}.webm`||f.name===`${question}.mp4`);
      if(!file){setMessage('No saved recording for this question.');return;}
      const result=await supabase.storage.from('recordings').download(`${folder}/${file.name}`);
      if(result.error)throw result.error;
      if(onLoad)onLoad(result.data);else setBlob(result.data);
      setMessage('Private recording loaded.');
    }catch(e){setError(apiError(e));}finally{setBusy(false);onBusy?.(false);}
  }
  return <div className="saved-recording"><Button className="secondary" busy={busy} disabled={disabled} onClick={()=>void load()}>Load saved recording</Button><Notice>{error}</Notice><p className="interview-help" role="status">{message}</p>{url&&(blob?.type.startsWith('video')?<video className="camera-preview" src={url} controls/>:<audio src={url} controls/>)}</div>;
}
