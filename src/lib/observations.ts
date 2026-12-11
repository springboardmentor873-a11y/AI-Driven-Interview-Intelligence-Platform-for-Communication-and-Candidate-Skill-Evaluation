export type Observations = {
  duration_seconds: number; voiced_seconds: number; pause_count: number; pause_seconds: number;
  transcript: string; transcript_source: 'browser' | 'gemini' | 'none';
  camera_samples: number; face_samples: number; forward_samples: number;
  audio_available: boolean; camera_available: boolean;
};
export const emptyObservations = (): Observations => ({duration_seconds:0,voiced_seconds:0,pause_count:0,pause_seconds:0,transcript:'',transcript_source:'none',camera_samples:0,face_samples:0,forward_samples:0,audio_available:false,camera_available:false});
export function textMetrics(text: string, duration: number) {
  const words = text.match(/\b[\w']+\b/g)?.length || 0;
  return {words,fillers:text.match(/\b(?:um|uh|erm|you know|i mean)\b/gi)?.length || 0,wpm:duration>0?Math.round(words*60/duration):null};
}
// Relative nose position is only a rough head-direction heuristic, not gaze.
export function approximatelyForward(points: {x:number;y:number}[]) {
  if (!points[1] || !points[33] || !points[263]) return false;
  const left=points[33],right=points[263],nose=points[1];
  const span=Math.abs(right.x-left.x);
  return span>.03 && Math.abs(nose.x-(left.x+right.x)/2)/span<.22 && Math.abs(left.y-right.y)/span<.18;
}
export class PauseTracker {
  voiced=0; pauses=0; silence=0; private pending=0; private started=false;
  sample(active:boolean,seconds:number) {
    if(active){if(this.started&&this.pending>=1.2){this.pauses++;this.silence+=this.pending;}this.pending=0;this.started=true;this.voiced+=seconds;}
    else if(this.started)this.pending+=seconds;
  }
}
