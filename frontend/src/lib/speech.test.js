import { countFillers, countWords } from './speech'

test('counts fillers and words', () => {
  const t = 'Um so basically I built it, you know, and uh it worked'
  expect(countFillers(t)).toBe(4)
  expect(countWords(t)).toBe(12)
  expect(countWords('   ')).toBe(0)
})
