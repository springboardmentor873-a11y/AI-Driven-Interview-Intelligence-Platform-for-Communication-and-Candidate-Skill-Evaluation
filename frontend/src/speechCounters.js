const wordPattern = /[\p{L}\p{N}][\p{L}\p{M}\p{N}]*(?:['’][\p{L}\p{M}\p{N}]+)*/gu

export function countWords(text) {
  return (text.match(wordPattern) || []).length
}

export function fillerSpans(text, phrases) {
  const words = [...text.matchAll(wordPattern)]
  const patterns = phrases.map((phrase) => phrase.split(' '))
  const spans = []
  for (let index = 0; index < words.length; index++) {
    const pattern = patterns.find((parts) =>
      parts.every((part, offset) => words[index + offset]?.[0].toLowerCase() === part)
    )
    if (!pattern) continue
    if (pattern[0] === 'like') {
      // Count "like" set off by punctuation, as in "Like, I think..." or "It's, like, hard."
      const word = words[index]
      const previous = words[index - 1]
      const before = previous ? text.slice(previous.index + previous[0].length, word.index) : ''
      const after = text.slice(word.index + word[0].length)
      if ((previous && !/[,;:!?.—–]/u.test(before)) || !/^\s*[,;:!?.—–]/u.test(after)) continue
    }
    const last = words[index + pattern.length - 1]
    spans.push({ start: words[index].index, end: last.index + last[0].length })
    index += pattern.length - 1
  }
  return spans
}

export function countFillers(text, phrases) {
  return fillerSpans(text, phrases).length
}
