import { assessmentCategoryLabel, assessmentSignalLabel, displayWeight } from '../reportLabels'

function FeedbackList({ title, items, empty, ordered = false }) {
  const List = ordered ? 'ol' : 'ul'
  return (
    <div className='min-w-0'>
      <h3 className='font-semibold'>{title}</h3>
      {items?.length ? (
        <List className={`mt-2 space-y-2 pl-5 text-sm text-ink/85 ${ordered ? 'list-decimal' : 'list-disc'}`}>
          {items.map((item, index) => <li key={index} className='break-words'>{item}</li>)}
        </List>
      ) : (
        <p className='mt-1 text-sm text-ink/75'>{empty}</p>
      )}
    </div>
  )
}

function CameraReport({ report, questions }) {
  const signals = report.details?.categories?.confidence?.sub_scores
  const frames = questions.reduce((count, question) => {
    const camera = question.sub_scores?.confidence
    return count + (camera?.eye_contact?.inputs?.frames_analysed ?? camera?.facial_engagement?.inputs?.frames_analysed ?? 0)
  }, 0)
  return (
    <section aria-labelledby='camera-report' className='rounded-2xl border border-sand bg-white/65 p-5'>
      <div className='flex flex-wrap items-center justify-between gap-2'>
        <h2 id='camera-report' className='font-display text-xl font-semibold'>Camera analysis</h2>
        {report.vision_used && <span className='rounded-full bg-saffron/25 px-2.5 py-1 text-xs font-semibold'>Experimental</span>}
      </div>
      {report.vision_used ? (
        <>
          <dl className='mt-3 space-y-2 text-sm'>
            <div className='flex justify-between gap-3'>
              <dt>Estimated eye contact</dt><dd className='font-semibold tabular-nums'>{displayWeight(signals?.eye_contact?.score)}</dd>
            </div>
            <div className='flex justify-between gap-3'>
              <dt>Expression indicator</dt><dd className='font-semibold tabular-nums'>{displayWeight(signals?.facial_engagement?.score)}</dd>
            </div>
            {frames > 0 && <div className='flex justify-between gap-3'><dt>Frames sampled</dt><dd className='font-semibold tabular-nums'>{frames}</dd></div>}
          </dl>
          <p className='mt-3 text-sm text-ink/75'>These estimates describe visible movements during practice.</p>
        </>
      ) : (
        <p className='mt-2 text-sm text-ink/75'>Camera analysis was not used.</p>
      )}
    </section>
  )
}

function ScoringNotes({ details }) {
  const omitted = details?.omitted_categories ?? []
  const categories = Object.entries(details?.categories ?? {}).filter(
    ([name, category]) => !omitted.includes(name) && category.omitted_signals?.length,
  )
  if (!omitted.length && !categories.length) return null
  return (
    <section aria-labelledby='scoring-notes' className='rounded-2xl bg-sand/65 p-5'>
      <h2 id='scoring-notes' className='font-display text-xl font-semibold'>Scoring notes</h2>
      <ul className='mt-2 list-disc space-y-2 pl-5 text-sm text-ink/85'>
        {omitted.length > 0 && (
          <li>Unavailable categories ({omitted.map((name) => assessmentCategoryLabel[name]).join(', ')}) were left out of the overall score.</li>
        )}
        {categories.map(([name, category]) => (
          <li key={name}>{assessmentCategoryLabel[name]} omitted {category.omitted_signals.map((signal) => assessmentSignalLabel[signal]).join(', ')}.</li>
        ))}
        <li>The available scores received the remaining weight.</li>
      </ul>
    </section>
  )
}

export default function ReportFeedback({ report, questions }) {
  const feedback = report.feedback ?? {}
  return (
    <div className='min-w-0 space-y-4'>
      <section aria-labelledby='practice-feedback' className='space-y-5 rounded-2xl border border-sand bg-white/65 p-5'>
        <h2 id='practice-feedback' className='font-display text-2xl font-semibold'>Practice feedback</h2>
        <FeedbackList title='Strengths' items={feedback.strengths} empty='No specific strengths were recorded.' />
        <FeedbackList title='Weaknesses' items={feedback.weaknesses} empty='No specific weaknesses were flagged.' />
        <FeedbackList title='Suggestions' items={feedback.suggestions} empty='No suggestions were recorded.' />
      </section>
      <section aria-label='Practice plan and topics' className='space-y-5 rounded-2xl border border-sand bg-white/65 p-5'>
        <FeedbackList title='Practice plan' items={feedback.practice_plan} empty='No practice plan was recorded.' ordered />
        <FeedbackList title='Learning topics' items={feedback.learning_topics} empty='No learning topics were recorded.' />
      </section>
      <CameraReport report={report} questions={questions} />
      <ScoringNotes details={report.details} />
    </div>
  )
}
