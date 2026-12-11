import { useEffect, useRef, useState } from 'react';
import type { FaceLandmarker } from '@mediapipe/tasks-vision';
import { approximatelyForward, emptyObservations, PauseTracker, textMetrics, type Observations } from '../lib/observations';

type Recognition = {continuous:boolean;interimResults:boolean;lang:string;onresult:((e:{results:ArrayLike<{isFinal:boolean;0:{transcript:string}}>})=>void)|null;onerror:((e:{error:string})=>void)|null;onend:(()=>void)|null;start:()=>void;stop:()=>void;abort:()=>void};
type SpeechWindow = Window & {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};

export default function LiveCoach({media,live,camera,onSnapshot,onTranscript}:{media:MediaStream|null;live:boolean;camera:boolean;onSnapshot:(value:Observations)=>void;onTranscript:(text:string)=>void}) {
  const preview=useRef<HTMLVideoElement>(null);
  const callbacks=useRef({onSnapshot,onTranscript});callbacks.current={onSnapshot,onTranscript};
  const [stats,setStats]=useState(emptyObservations);const [caption,setCaption]=useState('');
  const [speechStatus,setSpeechStatus]=useState('');const [cameraStatus,setCameraStatus]=useState('');const [audioStatus,setAudioStatus]=useState('');
  useEffect(()=>{
    if(!media)return;
    let stopped=false;let context:AudioContext|undefined;let face:FaceLandmarker|undefined;
    let recognition:Recognition|undefined;let audioTimer:ReturnType<typeof setInterval>|undefined;let faceTimer:ReturnType<typeof setInterval>|undefined;
    let restart:ReturnType<typeof setTimeout>|undefined;
    const began=performance.now();const observation=emptyObservations();const pauses=new PauseTracker();let completedText='';let currentText='';
    setStats(emptyObservations());setCaption('');setSpeechStatus('');setCameraStatus('');setAudioStatus('');
    function publish(){observation.duration_seconds=Math.min(180,(performance.now()-began)/1000);observation.voiced_seconds=pauses.voiced;observation.pause_count=pauses.pauses;observation.pause_seconds=pauses.silence;observation.transcript=(completedText+' '+currentText).trim().slice(0,4000);callbacks.current.onSnapshot({...observation});if(!stopped)setStats({...observation});}
    try{
      context=new AudioContext();const source=context.createMediaStreamSource(media);const analyser=context.createAnalyser();analyser.fftSize=1024;source.connect(analyser);void context.resume().catch(()=>{if(!stopped)setAudioStatus('Audio timing is unavailable in this browser.');});
      const samples=new Float32Array(analyser.fftSize);let last=performance.now();let ticks=0;
      audioTimer=setInterval(()=>{const now=performance.now();const dt=Math.min(.25,(now-last)/1000);last=now;if(context?.state!=='running')return;observation.audio_available=true;analyser.getFloatTimeDomainData(samples);const rms=Math.sqrt(samples.reduce((sum,v)=>sum+v*v,0)/samples.length);pauses.sample(rms>.018,dt);if(++ticks%5===0)publish();},100);
    }catch{setAudioStatus('Audio timing unavailable. Text feedback is still available.');}
    if(live){
      const Speech=(window as SpeechWindow).SpeechRecognition||(window as SpeechWindow).webkitSpeechRecognition;
      if(!Speech)setSpeechStatus('Live captions are unsupported in this browser. Save your recording and use Gemini transcription.');
      else{
        recognition=new Speech();recognition.continuous=true;recognition.interimResults=true;recognition.lang='en-IN';observation.transcript_source='browser';
        recognition.onresult=e=>{let interim='';let final='';for(let i=0;i<e.results.length;i++){if(e.results[i].isFinal)final+=e.results[i][0].transcript+' ';else interim+=e.results[i][0].transcript;}currentText=final;setCaption((completedText+' '+final+' '+interim).trim());publish();};
        recognition.onerror=e=>{setSpeechStatus(`Live captions stopped (${e.error}). Gemini transcription is available after saving.`);if(e.error!=='no-speech'){recognition!.onend=null;recognition?.abort();}};
        recognition.onend=()=>{if(stopped)return;completedText+=' '+currentText;currentText='';restart=setTimeout(()=>{if(!stopped)try{recognition?.start();}catch{setSpeechStatus('Live captions ended. Use Gemini after saving.');}},300);};
        try{recognition.start();setSpeechStatus('Live captions · English (India) · review for errors');}catch{setSpeechStatus('Live captions unavailable. Use Gemini after saving.');}
      }
    }
    if(camera&&preview.current){
      preview.current.srcObject=media;setCameraStatus('Loading local camera monitoring…');
      void (async()=>{try{
        const {FaceLandmarker,FilesetResolver}=await import('@mediapipe/tasks-vision');
        const files=await FilesetResolver.forVisionTasks('/mediapipe/wasm');
        const detector=await FaceLandmarker.createFromOptions(files,{baseOptions:{modelAssetPath:'/mediapipe/face_landmarker.task'},runningMode:'VIDEO',numFaces:2,outputFaceBlendshapes:false,outputFacialTransformationMatrixes:false});
        if(stopped){detector.close();return;}face=detector;
        faceTimer=setInterval(()=>{if(stopped||document.hidden||!preview.current||preview.current.readyState<2)return;try{const result=detector.detectForVideo(preview.current,performance.now());observation.camera_available=true;observation.camera_samples++;if(result.faceLandmarks.length===1){observation.face_samples++;const forward=approximatelyForward(result.faceLandmarks[0]);if(forward)observation.forward_samples++;setCameraStatus(forward?'One face visible · approximately facing camera':'One face visible · head turned or tilted');}else setCameraStatus(result.faceLandmarks.length?'Multiple faces · direction not measured':'No face detected');publish();}catch{setCameraStatus('Camera monitoring unavailable. Recording continues.');if(faceTimer)clearInterval(faceTimer);}},700);
      }catch{if(!stopped)setCameraStatus('Camera model could not load. Recording continues without monitoring.');}})();
    }
    return()=>{stopped=true;if(audioTimer)clearInterval(audioTimer);if(faceTimer)clearInterval(faceTimer);if(restart)clearTimeout(restart);if(recognition){recognition.onend=null;recognition.onresult=null;recognition.onerror=null;recognition.abort();}publish();face?.close();void context?.close();};
  },[media,live,camera]);
  const metrics=textMetrics(stats.transcript,stats.duration_seconds);
  return <div className="live-coach"><video ref={preview} autoPlay muted playsInline className="monitor-video" aria-hidden="true"/>
    {live&&<div className="live-caption"><strong>Live transcript</strong><p>{caption||'Your words will appear here while you speak.'}</p><small>{speechStatus}</small></div>}
    <div className="observation-grid"><span><strong>{metrics.words}</strong>finalized words</span><span><strong>{metrics.fillers}</strong>filler phrases</span><span><strong>{metrics.wpm??'—'}</strong>words / minute</span><span><strong>{stats.pause_count}</strong>pauses ≥ 1.2s</span></div>
    {audioStatus&&<p className="interview-help">{audioStatus}</p>}{camera&&<p className="interview-help">{cameraStatus}. Camera observations stay local until you save them. Not eye tracking, confidence, or emotion measurement.</p>}
    <p className="interview-help">Pauses use microphone energy between voiced segments; background noise can affect estimates. Leading and trailing silence are excluded.</p>
  </div>;
}
