import assert from 'node:assert/strict'
import { mock, test } from 'node:test'
import { canViewAssessment, loadAssessment } from '../src/api/assessment.js'
import { countFillers, fillerSpans } from '../src/speechCounters.js'

const ready = { status: 'ready', overall_score: 75.2 }
const notFound = { response: { status: 404 } }
const options = (overrides = {}) => ({ signal: new AbortController().signal, ...overrides })

test('completed or abandoned interviews need an answer, and assessed interviews can reopen', () => {
  assert.equal(canViewAssessment(null), false)
  assert.equal(canViewAssessment({ status: 'in_progress', answered_count: 1 }), false)
  assert.equal(canViewAssessment({ status: 'completed', answered_count: 0 }), false)
  assert.equal(canViewAssessment({ status: 'completed', answered_count: 1 }), true)
  assert.equal(canViewAssessment({ status: 'abandoned', answered_count: 1 }), true)
  assert.equal(canViewAssessment({ status: 'assessed', answered_count: 0 }), true)
})

test('an existing ready report is returned without another POST', async () => {
  const api = { get: mock.fn(async () => ({ data: ready })), post: mock.fn() }
  assert.equal(await loadAssessment(api, 12, options()), ready)
  assert.equal(api.get.mock.calls[0].arguments[0], '/interviews/12/assessment/')
  assert.equal(api.post.mock.callCount(), 0)
})

test('a missing report starts once, then a pending report is polled by GET', async () => {
  const api = {
    get: mock.fn(async () => ({ data: ready })),
    post: mock.fn(async () => ({ data: { status: 'pending' } })),
  }
  api.get.mock.mockImplementationOnce(async () => { throw notFound })
  api.get.mock.mockImplementationOnce(async () => ({ data: { status: 'pending' } }), 1)
  const wait = mock.fn(async () => {})
  assert.equal(await loadAssessment(api, 12, options({ wait })), ready)
  assert.equal(api.post.mock.calls[0].arguments[0], '/interviews/12/assess/')
  assert.equal(api.post.mock.callCount(), 1)
  assert.equal(api.get.mock.callCount(), 3)
  assert.equal(wait.mock.callCount(), 2)
})

test('failed assessment shows an error and retry uses POST', async () => {
  const api = {
    get: mock.fn(async () => ({ data: { status: 'failed' } })),
    post: mock.fn(async () => ({ data: ready })),
  }
  await assert.rejects(loadAssessment(api, 12, options()), /could not finish the assessment/i)
  assert.equal(await loadAssessment(api, 12, options({ retry: true })), ready)
  assert.equal(api.get.mock.callCount(), 1)
  assert.equal(api.post.mock.callCount(), 1)
})

test('a missing saved report for an assessed interview does not start a new assessment', async () => {
  const api = { get: mock.fn(async () => { throw notFound }), post: mock.fn() }
  await assert.rejects(loadAssessment(api, 12, options({ existingOnly: true })), (error) => error === notFound)
  assert.equal(api.post.mock.callCount(), 0)
})

test('aborting a pending assessment stops its polling requests', async () => {
  const controller = new AbortController()
  const api = {
    get: mock.fn(async () => {
      setTimeout(() => controller.abort(), 0)
      return { data: { status: 'pending' } }
    }),
  }
  await assert.rejects(loadAssessment(api, 12, { signal: controller.signal }), { name: 'AbortError' })
  assert.equal(api.get.mock.callCount(), 1)
})

test('transcript highlights match the live counter and preserve the original text', () => {
  const text = '🙂 Um, YOU  know, I like queues. Like, they are, like, practical.'
  const phrases = ['um', 'you know', 'like']
  const spans = fillerSpans(text, phrases)
  assert.deepEqual(spans.map(({ start, end }) => text.slice(start, end)), ['Um', 'YOU  know', 'Like', 'like'])
  assert.equal(countFillers(text, phrases), spans.length)
  assert.deepEqual(fillerSpans('<script>Nothing</script>', phrases), [])
})
