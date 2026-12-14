import { fillerSpans } from '../speechCounters'
import { assessmentSignalLabel } from '../reportLabels'

const questionStatus = {
  answered: 'Answered',
  skipped: 'Skipped',
  expired: 'Time ran out',
  pending: 'Unanswered',
  unanswered: 'Unanswered',
}

function Transcript({ text, phrases }) {
  const parts = []
  let offset = 0
  for (const { start, end } of fillerSpans(text, phrases)) {
    parts.push(text.slice(offset, start))
    parts.push(
      <mark key={start} className='rounded-sm bg-saffron/40 px-0.5 text-ink'>{text.slice(start, end)}</mark>,
    )
    offset = end
  }
  parts.push(text.slice(offset))
  return <p className='whitespace-pre-wrap break-words text-sm leading-relaxed text-ink/85'>{parts}</p>
}

function TopicList({ title, topics, tone }) {
  return (
    <div className='min-w-0'>
      <h4 className='text-sm font-semibold'>{title}</h4>
      {topics.length ? (
        <ul className='mt-2 flex flex-wrap gap-1.5'>
          {topics.map((topic, index) => (
            <li key={index} className={`max-w-full break-words rounded-lg px-2 py-1 text-xs ${tone}`}>{topic}</li>
          ))}
        </ul>
      ) : (
        <p className='mt-1 text-sm text-ink/70'>None recorded</p>
      )}
    </div>
  )
}

function QuestionReport({ question, fillerPhrases }) {
  const pace = question.metrics?.words_per_minute
  const topics = question.metrics
  const technicalOmissions = question.omitted_signals?.technical_relevance ?? []
  return (
    <li className='min-w-0 rounded-2xl border border-sand bg-white/65 p-5'>
      <div className='flex flex-wrap items-center justify-between gap-2'>
        <p className='text-xs font-semibold text-ink/75'>Question {question.order_no}</p>
        <span className='rounded-full bg-sand/65 px-2.5 py-1 text-xs font-semibold'>
          {questionStatus[question.status] ?? 'Unanswered'}
        </span>
      </div>
      <h3 className='mt-2 break-words font-semibold'>{question.question_text}</h3>
      {question.status === 'answered' && (
        <div className='mt-4 space-y-4'>
          <div className='rounded-xl bg-sand/60 p-4'>
            <div className='mb-2 flex flex-wrap justify-between gap-2 text-sm'>
              <h4 className='font-semibold'>Transcript</h4>
              <span className='tabular-nums text-ink/75'>
                {Number.isFinite(pace) ? `${Math.round(pace)} words per minute` : 'Words per minute unavailable'}
              </span>
            </div>
            {question.answer_text ? (
              <Transcript text={question.answer_text} phrases={fillerPhrases} />
            ) : (
              <p className='text-sm text-ink/75'>No transcript was saved for this answer.</p>
            )}
          </div>
          {Array.isArray(topics?.covered_topics) && Array.isArray(topics?.missing_topics) && (
            <div className='grid gap-3 sm:grid-cols-2'>
              <TopicList title='Topics covered' topics={topics.covered_topics} tone='bg-moss/10 text-moss' />
              <TopicList title='Topics missing' topics={topics.missing_topics} tone='bg-saffron/20 text-ink' />
            </div>
          )}
          {question.evidence?.length > 0 && (
            <div>
              <h4 className='text-sm font-semibold'>AI evidence</h4>
              {question.evidence.map((quote, index) => (
                <blockquote key={index} className='mt-2 whitespace-pre-wrap break-words border-l-2 border-moss/50 pl-3 text-sm text-ink/80'>
                  “{quote}”
                </blockquote>
              ))}
            </div>
          )}
          {question.improvements?.length > 0 && (
            <div>
              <h4 className='text-sm font-semibold'>AI improvements</h4>
              <ul className='mt-1 list-disc space-y-1 pl-5 text-sm text-ink/80'>
                {question.improvements.map((item, index) => <li key={index} className='break-words'>{item}</li>)}
              </ul>
            </div>
          )}
          {technicalOmissions.length > 0 && (
            <p className='text-xs text-ink/75'>
              This question’s score left out {technicalOmissions.map((name) => assessmentSignalLabel[name]).join(', ')}.
            </p>
          )}
        </div>
      )}
    </li>
  )
}

export default function ReportAnswers({ questions, fillerPhrases }) {
  return (
    <section aria-labelledby='question-report'>
      <h2 id='question-report' className='font-display text-2xl font-semibold'>Question breakdown</h2>
      {questions.length ? (
        <>
          {fillerPhrases.length > 0 && questions.some((question) => question.answer_text) && (
            <p className='mt-1 text-sm text-ink/75'><span className='rounded-sm bg-saffron/40 px-0.5'>Highlight</span> marks filler words.</p>
          )}
          <ol className='mt-3 space-y-3'>
            {questions.map((question) => (
              <QuestionReport key={question.question_id} question={question} fillerPhrases={fillerPhrases} />
            ))}
          </ol>
        </>
      ) : (
        <p className='mt-2 text-sm text-ink/75'>There are no questions in this report.</p>
      )}
    </section>
  )
}
