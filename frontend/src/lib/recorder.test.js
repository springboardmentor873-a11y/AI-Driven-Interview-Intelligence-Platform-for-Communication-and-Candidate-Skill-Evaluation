import { submitAnswer } from './recorder'
import { api } from '../api'

jest.mock('../api', () => ({ api: { post: jest.fn(), put: jest.fn() }, CSRF_HEADERS: {} }))

test('submit retries when the server reports missing chunks, then succeeds', async () => {
  api.post
    .mockRejectedValueOnce({ response: { status: 409, data: { missing: [[0, 2]] } } })
    .mockResolvedValueOnce({ data: { next_question: null, answered: 1, total: 1 } })
  const uploader = { waitUntilEmpty: jest.fn().mockResolvedValue(true) }
  const res = await submitAnswer(1, 9, { manifest: { 0: 3 } }, uploader)
  expect(res.answered).toBe(1)
  expect(api.post).toHaveBeenCalledTimes(2)
  expect(uploader.waitUntilEmpty).toHaveBeenCalled()
})
