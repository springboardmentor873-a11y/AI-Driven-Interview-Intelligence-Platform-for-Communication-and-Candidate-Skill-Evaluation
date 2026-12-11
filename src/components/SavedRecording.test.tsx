// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import SavedRecording from './SavedRecording';
const storage=vi.hoisted(()=>({list:vi.fn(),download:vi.fn()}));
vi.mock('../lib/supabase',()=>({supabase:{storage:{from:()=>storage}}}));
afterEach(()=>{cleanup();vi.clearAllMocks();});
it('loads only the requested question from the owner session folder',async()=>{
 const file=new Blob(['sample'],{type:'audio/webm'});const load=vi.fn();
 storage.list.mockResolvedValue({data:[{name:'3.webm'},{name:'1.webm'}],error:null});storage.download.mockResolvedValue({data:file,error:null});
 render(<SavedRecording userId="owner" sessionId="session" question={1} onLoad={load}/>);
 fireEvent.click(screen.getByRole('button',{name:'Load saved recording'}));
 await waitFor(()=>expect(load).toHaveBeenCalledWith(file));
 expect(storage.list).toHaveBeenCalledWith('owner/session',expect.anything());
 expect(storage.download).toHaveBeenCalledWith('owner/session/1.webm');
});
it('does not download unrelated files when this question has no recording',async()=>{
 storage.list.mockResolvedValue({data:[{name:'3.webm'}],error:null});
 render(<SavedRecording userId="owner" sessionId="session" question={1}/>);
 fireEvent.click(screen.getByRole('button',{name:'Load saved recording'}));
 await screen.findByText('No saved recording for this question.');
 expect(storage.download).not.toHaveBeenCalled();
});
