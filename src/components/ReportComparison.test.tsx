// @vitest-environment jsdom
import { afterEach, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import ReportComparison from './ReportComparison';
import type { Report } from '../lib/workflows';
afterEach(cleanup);
it('limits comparison to three and clears selection when filtering',()=>{
 const reports=Array.from({length:4},(_,i)=>({id:String(i),session_id:String(i),user_id:`person${i}`,score:70,created_at:'2026-12-01',report:{summary:`Summary ${i}`,communication:70,relevance:70,organization:70,improvements:['Practice an example']}} as Report));
 const sessions=reports.map((r,i)=>({id:r.id,target_role:i?'Developer':'Designer',difficulty:'beginner',interview_type:'technical'}));
 render(<MemoryRouter><ReportComparison reports={reports} sessions={sessions}/></MemoryRouter>);
 const checks=screen.getAllByRole('checkbox');checks.slice(0,3).forEach(c=>fireEvent.click(c));
 expect((checks[3] as HTMLInputElement).disabled).toBe(true);
 expect(screen.getAllByText('Read evidence and feedback')).toHaveLength(3);
 fireEvent.change(screen.getByLabelText('Role'),{target:{value:'Designer'}});
 expect(screen.queryByText('Read evidence and feedback')).toBeNull();
 expect(screen.getAllByRole('checkbox')).toHaveLength(1);
});
