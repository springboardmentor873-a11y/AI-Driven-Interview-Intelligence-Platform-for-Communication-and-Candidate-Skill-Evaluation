// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import ResumeIntelligence from './ResumeIntelligence';
const mocks=vi.hoisted(()=>({get:vi.fn(),post:vi.fn()}));
vi.mock('../lib/api',()=>({api:mocks}));
afterEach(()=>{cleanup();vi.clearAllMocks();});
it('requires consent and carries reviewed context into setup',async()=>{
 mocks.get.mockResolvedValue({data:null});mocks.post.mockResolvedValue({data:{analysis:{summary:'Built an API',skills:['Python'],technologies:[],experience:[],education:[],improvements:['Add outcomes']}}});
 function Destination(){const location=useLocation();return <p>{location.state.resumeContext}</p>;}
 render(<MemoryRouter><Routes><Route path="/" element={<ResumeIntelligence/>}/><Route path="/interview" element={<Destination/>}/></Routes></MemoryRouter>);
 expect((screen.getByRole('button',{name:'Analyze resume'}) as HTMLButtonElement).disabled).toBe(true);
 fireEvent.click(screen.getByRole('checkbox'));fireEvent.click(screen.getByRole('button',{name:'Analyze resume'}));
 fireEvent.click(await screen.findByRole('button',{name:'Review interview context'}));
 expect(await screen.findByText(/Skills: Python/)).toBeTruthy();expect(mocks.post).toHaveBeenCalledTimes(1);
});
