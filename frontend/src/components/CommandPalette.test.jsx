import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import CommandPalette from './CommandPalette'

jest.mock('../auth', () => ({ useAuth: () => ({ user: { role: 'recruiter', name: 'R' } }) }))

test('Ctrl+K opens the palette and filters commands', () => {
  render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><CommandPalette /></MemoryRouter>)
  fireEvent.keyDown(window, { key: 'k', ctrlKey: true })
  const input = screen.getByRole('combobox', { name: 'Search commands' })
  fireEvent.change(input, { target: { value: 'calib' } })
  expect(screen.getByRole('option', { name: /Calibration/ })).toBeInTheDocument()
  expect(screen.queryByRole('option', { name: /Live interviews/ })).not.toBeInTheDocument()
})

test('? shows the shortcut list', () => {
  render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><CommandPalette /></MemoryRouter>)
  fireEvent.keyDown(window, { key: '?' })
  expect(screen.getByRole('dialog', { name: 'Keyboard shortcuts' })).toBeInTheDocument()
  expect(screen.getByText('Review queue: low-confidence scores')).toBeInTheDocument()
})
