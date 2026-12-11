import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { supabase } from '../lib/supabase';
import { apiError } from '../lib/workflows';
import { Button, Field, Loading, Notice } from '../components/ui';
type Item={id:string;title:string;due_at:string;read_at:string|null;emailed_at:string|null};
export default function Notifications(){
 const {session}=useAuth();
 const [items,setItems]=useState<Item[]>([]);
 const [error,setError]=useState('');
 const [busy,setBusy]=useState(false);
 const [loading,setLoading]=useState(true);
 const [refresh,setRefresh]=useState(0);
 useEffect(()=>{
   let active=true;
   async function load(){
     if(!supabase||!session){setLoading(false);return;}
     const {data,error}=await supabase.from('notifications').select('id,title,due_at,read_at,emailed_at').eq('user_id',session.user.id).order('due_at',{ascending:false}).limit(100);
     if(active){if(error)setError(apiError(error));else {setItems(data||[]);setError('');}setLoading(false);}
   }
   void load();const timer=setInterval(()=>{if(!document.hidden)void load();},30000);
   return()=>{active=false;clearInterval(timer);};
 },[session?.user.id,refresh]);
 async function add(e:React.FormEvent<HTMLFormElement>){
   e.preventDefault();if(!supabase||!session||busy)return;
   const form=e.currentTarget;const data=new FormData(form);setBusy(true);setError('');
   try{
     const date=new Date(String(data.get('date')));const title=String(data.get('title')).trim();
     if(!Number.isFinite(date.getTime())||date.getTime()<=Date.now())throw new Error('Choose a future date and time.');
     if(!title)throw new Error('Enter a reminder.');
     const {error}=await supabase.from('notifications').insert({user_id:session.user.id,title,due_at:date.toISOString()});
     if(error)throw error;form.reset();setRefresh(v=>v+1);
   }catch(err){setError(apiError(err));}finally{setBusy(false);}
 }
 async function update(id:string,remove=false){
   if(!supabase||busy)return;setBusy(true);setError('');
   try{const query=remove?supabase.from('notifications').delete():supabase.from('notifications').update({read_at:new Date().toISOString()});const {error}=await query.eq('id',id);if(error)throw error;setRefresh(v=>v+1);}
   catch(err){setError(apiError(err));}finally{setBusy(false);}
 }
 return <div className="reports-page"><div className="page-heading"><div><h1>Notifications & reminders</h1><p>Plan your next practice and keep track of session updates.</p></div><Button className="secondary" disabled={busy} onClick={()=>setRefresh(v=>v+1)}>Refresh</Button></div><Notice>{error}</Notice><form className="card" onSubmit={add}><h2>Schedule a practice reminder</h2><div className="form-grid"><Field label="Reminder" name="title" required maxLength={160} placeholder="Practice technical questions"/><Field label="Date and time" name="date" type="datetime-local" required/></div><Button busy={busy}>Add reminder</Button><p className="interview-help">Times use your device timezone. Email requires an enabled email service and your <Link to="/settings">Settings preferences</Link>. Reminders remain visible here without email.</p></form><section className="card"><h2>Your updates</h2>{loading?<Loading/>:!items.length?<p className="interview-help">No updates yet.</p>:items.map(item=><div className="notification-row" key={item.id}><div><strong>{item.title}</strong><p>{new Date(item.due_at).toLocaleString()} · {item.read_at?'Read':new Date(item.due_at)>new Date()?'Scheduled':'Due'}{item.emailed_at?' · Emailed':''}</p></div><div className="resume-actions">{!item.read_at&&<Button className="secondary" disabled={busy} onClick={()=>void update(item.id)}>Mark read</Button>}<Button className="secondary" disabled={busy} onClick={()=>void update(item.id,true)}>Delete</Button></div></div>)}</section></div>;
}
