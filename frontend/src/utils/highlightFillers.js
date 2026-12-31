const DEFAULT_FILLERS = [
  'you know',
  'i mean',
  'kind of',
  'sort of',
  'or something',
  'to be honest',
  'at the end of the day',
  'basically',
  'actually',
  'literally',
  'honestly',
  'seriously',
  'umm',
  'um',
  'uhh',
  'uh',
  'err',
  'er',
  'like',
];

/**
 * Splits transcript text into plain and filler-word segments for interactive inline highlighting.
 */
export function tokenizeTranscriptWithFillers(text, detectedFillers = {}) {
  if (!text) return [];
  const customTerms = Object.keys(detectedFillers || {}).map((t) => t.toLowerCase());
  const terms = Array.from(new Set([...customTerms, ...DEFAULT_FILLERS])).sort(
    (a, b) => b.length - a.length
  );
  const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const regex = new RegExp(`(\\b(?:${escaped.join('|')})\\b)`, 'gi');

  return text.split(regex).filter(Boolean).map((part) => {
    const lower = part.toLowerCase();
    const isFiller = terms.includes(lower);
    return { text: part, isFiller };
  });
}
