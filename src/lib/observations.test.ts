import {expect,it} from 'vitest';
import {PauseTracker,approximatelyForward,textMetrics} from './observations';
it('counts phrases and computes pace from recording duration',()=>{
 expect(textMetrics('Um I mean we test code',30)).toEqual({words:6,fillers:2,wpm:12});
 expect(textMetrics('',0).wpm).toBeNull();
});
it('counts only pauses between voiced segments, not leading/trailing silence',()=>{
 const p=new PauseTracker();p.sample(false,3);p.sample(true,1);p.sample(false,1.5);p.sample(true,1);p.sample(false,4);
 expect(p.pauses).toBe(1);expect(p.silence).toBe(1.5);expect(p.voiced).toBe(2);
});
it('does not label a turned face as approximately forward',()=>{
 const points=Array.from({length:264},()=>({x:.5,y:.5}));points[33]={x:.3,y:.4};points[263]={x:.7,y:.4};
 expect(approximatelyForward(points)).toBe(true);points[1]={x:.68,y:.6};expect(approximatelyForward(points)).toBe(false);
 expect(approximatelyForward([])).toBe(false);
});
