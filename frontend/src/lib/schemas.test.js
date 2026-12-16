import { dashboardSchema, reportSchema } from './schemas'

const report = {
  session: { id: 3, title: 'Backend Engineer mock', interview_type: 'technical', status: 'completed', mode: 'practice' },
  candidate: { id: 2, name: 'Riya Sharma' },
  scores: { communication: 81.2, confidence: 74, technical: null, professionalism: 90, overall: 79.5, rating: 'Good' },
  questions: [{ id: 9, text: 'How would you design rate limiting?', skipped: false, answer: { scores: { overall: 82 } } }, { id: 10, text: 'Q', skipped: true, answer: null }],
  feedback: { headline: 'Clear structure.' }, flags: { receipts: true }, overrides: [], extra_field: 'servers may add fields',
}

test('report contract accepts the server shape and extra fields', () => {
  expect(reportSchema.safeParse(report).success).toBe(true)
})

test('report contract names the field that broke', () => {
  const bad = { ...report, session: { ...report.session, interview_type: undefined } }
  const r = reportSchema.safeParse(bad)
  expect(r.success).toBe(false)
  expect(r.error.issues[0].path.join('.')).toBe('session.interview_type')
})

test('dashboard contract accepts nullable scores', () => {
  const d = { total_sessions: 0, pending_sessions: [], averages: { overall: null }, best_score: null, improvement: null, trend: [], skill_wise: [], weak_area_prediction: [] }
  expect(dashboardSchema.safeParse(d).success).toBe(true)
})
