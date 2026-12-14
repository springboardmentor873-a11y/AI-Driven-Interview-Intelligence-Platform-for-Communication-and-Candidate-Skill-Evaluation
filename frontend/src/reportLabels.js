export const assessmentCategoryLabel = {
  communication: 'Communication',
  confidence: 'Confidence indicator',
  technical_relevance: 'Technical relevance',
  professionalism: 'Professionalism',
}

export const assessmentSignalLabel = {
  pace: 'Speaking pace',
  fillers: 'Filler words',
  clarity: 'Speech recognition clarity',
  answer_length: 'Answer length',
  grammar: 'Grammar',
  hesitation: 'First-word delay',
  speaking_continuity: 'Speaking continuity',
  eye_contact: 'Estimated eye contact',
  facial_engagement: 'Expression indicator',
  question_relevance: 'Question relevance',
  ai_judgment: 'AI rubric judgment',
  topic_coverage: 'Keyword coverage',
  time_management: 'Time management',
  response_organisation: 'Response organisation',
  professional_language: 'Professional language',
  etiquette: 'Questions answered',
}

export function displayScore(value) {
  return Number.isFinite(value) ? value.toFixed(1) : 'Unavailable'
}

const weightFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })
export function displayWeight(value) {
  return Number.isFinite(value) ? `${weightFormat.format(value)}%` : 'Unavailable'
}
