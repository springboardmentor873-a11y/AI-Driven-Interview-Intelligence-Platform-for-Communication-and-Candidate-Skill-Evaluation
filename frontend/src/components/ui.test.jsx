import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { EvidenceChip } from './Evidence'
import { Score, ScoreBar, Segmented, bandOf, barTone, tone } from './ui'

test('score bar shows the value with an accessible meter', () => {
  render(<ScoreBar label="Eye contact" score={72.4} reason="Looked at the screen 72% of the time" />)
  expect(screen.getByText('Eye contact')).toBeInTheDocument()
  expect(screen.getByText('72')).toBeInTheDocument()
  expect(screen.getByRole('meter')).toHaveAttribute('aria-label', 'Eye contact: 72 out of 100, Average')
})

test('a missing score says insufficient evidence instead of a number', () => {
  render(<ScoreBar label="Facial engagement" score={null} />)
  expect(screen.getByText('Insufficient evidence')).toBeInTheDocument()
  expect(screen.queryByRole('meter')).not.toBeInTheDocument()
  render(<Score value={null} abstainText="n/a" />)
  expect(screen.getByText('n/a')).toBeInTheDocument()
})

test('score meaning is carried by number and ramp position, not hue', () => {
  expect(tone(90)).toBe('text-ink')
  expect(tone(30)).toBe('text-ink')
  expect(tone(null)).toBe('text-faint')
  expect(barTone(95)).toBe('bg-ramp-5')
  expect(barTone(20)).toBe('bg-ramp-1')
  expect(bandOf(89.5)).toBe('Excellent')
  expect(bandOf(89.4)).toBe('Good')
})

test('evidence chip jumps to the cited moment', () => {
  const onJump = jest.fn()
  render(<EvidenceChip e={{ start: 72.5, end: 75, quote: 'we cut latency by 40 percent', question_id: 3, question_order: 2 }} onJump={onJump} showQuestion />)
  const btn = screen.getByRole('button', { name: /Play from 1:12/ })
  expect(btn).toHaveTextContent('Q2 1:12')
  fireEvent.click(btn)
  expect(onJump).toHaveBeenCalledWith(72.5, 3)
})

test('segmented control is a keyboard-reachable radio group', () => {
  const onChange = jest.fn()
  render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Segmented name="Difficulty" value="easy" onChange={onChange} options={[['easy', 'Easy'], ['hard', 'Hard']]} /></MemoryRouter>)
  expect(screen.getByRole('radiogroup', { name: 'Difficulty' })).toBeInTheDocument()
  expect(screen.getByRole('radio', { name: 'Easy' })).toHaveAttribute('aria-checked', 'true')
  fireEvent.click(screen.getByRole('radio', { name: 'Hard' }))
  expect(onChange).toHaveBeenCalledWith('hard')
})
