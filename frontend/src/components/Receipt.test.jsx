import { fireEvent, render, screen } from '@testing-library/react'
import Receipt, { receiptLines, sortLines } from './Receipt'

const answer = {
  scores: { categories: {
    technical: { parameters: {
      technical_accuracy: { score: 75, basis: 'judged', status: 'ok', level: 4, evidence: [{ start: 12.5, end: 14, i0: 30, i1: 34, quote: 'I added a circuit breaker' }] },
      domain_knowledge: { score: null, basis: 'judged', status: 'unverified', claimed_level: 5, unmatched_quotes: ['I built a global CDN'], evidence: [] },
      problem_solving: { score: 80, basis: 'judged', status: 'overridden', level: 3, evidence: [{ start: 3, end: 4, i0: 5, i1: 6, quote: 'first I measured' }],
        override: { previous: 50, version: 1, reason_code: 'missing_context', note: 'Explained in follow-up' } },
    } },
    communication: { parameters: {
      speaking_pace: { score: 90, basis: 'measured', status: 'ok', reason: '142 wpm, target 130 to 160', evidence: [{ start: 0.5, end: 60, i0: 0, i1: 120, quote: 'whole', label: 'whole answer' }] },
    } },
  } },
}

test('receipt lines carry evidence timing, and whole-answer windows are not moments', () => {
  const lines = receiptLines(answer)
  const acc = lines.find((l) => l.param === 'technical_accuracy')
  expect(acc.t).toBe(12.5)
  expect(lines.find((l) => l.param === 'speaking_pace').t).toBeNull()
  expect(sortLines(lines, 'time')[0].param).toBe('problem_solving')
})

test('unverified lines are labelled and overrides show the struck original', () => {
  const lines = receiptLines(answer)
  render(<Receipt lines={lines} activeKey={null} onActivate={() => {}} sort="rubric" setSort={() => {}} />)
  expect(screen.getByText('Unverified')).toBeInTheDocument()
  expect(screen.getByLabelText('original 50').tagName).toBe('S')
  expect(screen.getByText('142 wpm, target 130 to 160')).toBeInTheDocument()
})

test('activating a line reports it so the replay can seek to its moment', () => {
  const lines = receiptLines(answer)
  const onActivate = jest.fn()
  render(<Receipt lines={lines} activeKey={null} onActivate={onActivate} sort="rubric" setSort={() => {}} />)
  fireEvent.click(screen.getByRole('button', { name: /Technical accuracy: 75, at 0:12/ }))
  expect(onActivate).toHaveBeenCalledWith(expect.objectContaining({ param: 'technical_accuracy', t: 12.5 }))
})
