// @vitest-environment jsdom
import {act,cleanup,render,screen} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import LiveCoach from './LiveCoach';
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.useRealTimers();});
it('shows live interim text, publishes final text and aborts recognition on unmount',()=>{
 let instance:any;
 class Speech {continuous=false;interimResults=false;lang='';onresult:any;onerror:any;onend:any;start=vi.fn();stop=vi.fn();abort=vi.fn();constructor(){instance=this;}}
 vi.stubGlobal('SpeechRecognition',Speech);
 const snapshot=vi.fn();const view=render(<LiveCoach media={{} as MediaStream} live camera={false} onSnapshot={snapshot} onTranscript={()=>{}}/>);
 act(()=>instance.onresult({results:[{isFinal:false,0:{transcript:'Working through'}}]}));
 expect(screen.getByText('Working through')).toBeTruthy();
 act(()=>instance.onresult({results:[{isFinal:true,0:{transcript:'Working through a problem'}}]}));
 expect(snapshot.mock.lastCall?.[0].transcript).toBe('Working through a problem');
 view.unmount();expect(instance.abort).toHaveBeenCalled();expect(instance.onend).toBeNull();
});
it('offers Gemini when the browser lacks speech recognition',()=>{
 vi.stubGlobal('SpeechRecognition',undefined);vi.stubGlobal('webkitSpeechRecognition',undefined);
 render(<LiveCoach media={{} as MediaStream} live camera={false} onSnapshot={()=>{}} onTranscript={()=>{}}/>);
 expect(screen.getByText(/Live captions are unsupported/)).toBeTruthy();
});
