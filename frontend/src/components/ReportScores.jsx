import { assessmentCategoryLabel, assessmentSignalLabel, displayScore, displayWeight } from '../reportLabels'

const storedScore = {
  communication: 'communication',
  confidence: 'confidence_indicator',
  technical_relevance: 'technical_relevance',
  professionalism: 'professionalism',
}

function OverallScore({ report }) {
  const hasScore = Number.isFinite(report.overall_score)
  const fill = hasScore ? Math.max(0, Math.min(100, report.overall_score)) : 0

  return (
    <section aria-labelledby='overall-score' className='flex flex-wrap items-center gap-6 rounded-3xl bg-ink p-6 text-paper sm:gap-9 sm:p-8'>
      <div className='relative grid size-36 shrink-0 place-content-center text-center sm:size-40'>
        <svg aria-hidden='true' viewBox='0 0 120 120' className='absolute inset-0 size-full -rotate-90' fill='none'>
          <circle cx='60' cy='60' r='52' className='stroke-paper/20' strokeWidth='8' />
          {fill > 0 && (
            <circle
              cx='60' cy='60' r='52' className='stroke-saffron' strokeWidth='8'
              pathLength='100' strokeDasharray={`${fill} 100`} strokeLinecap='round'
            />
          )}
        </svg>
        <span className='font-display text-4xl font-semibold tabular-nums'>
          {hasScore ? displayScore(report.overall_score) : '—'}
        </span>
        <span className='text-sm text-paper/75'>{hasScore ? 'out of 100' : 'Unavailable'}</span>
      </div>
      <div className='min-w-0 space-y-2'>
        <h2 id='overall-score' className='text-sm font-semibold text-paper/75'>Overall score</h2>
        {report.rating && <p className='font-display text-3xl font-semibold sm:text-4xl'>{report.rating}</p>}
        <span className='inline-flex rounded-full bg-paper/15 px-3 py-1 text-xs font-semibold'>
          {report.ai_used ? 'AI-assisted' : 'Basic analysis'}
        </span>
      </div>
    </section>
  )
}

function SubScore({ name, signal, categoryName, questions }) {
  const methods = new Set(
    questions
      .map((question) => question.sub_scores?.[categoryName]?.[name])
      .filter((entry) => entry?.explanation && (entry.score != null || signal.score == null))
      .map((entry) => entry.explanation),
  )
  methods.delete(signal.explanation)
  const missingIds = signal.inputs?.missing_question_ids ?? []
  const partiallyMissing = signal.score != null ? questions.filter((question) => missingIds.includes(question.question_id)) : []
  return (
    <li className='space-y-1 py-3 text-sm'>
      <div className='flex flex-wrap items-baseline justify-between gap-x-2'>
        <span className='font-semibold'>{assessmentSignalLabel[name] ?? name}</span>
        <span className='font-semibold tabular-nums'>{displayScore(signal.score)}</span>
      </div>
      <p className='text-ink/75'>{signal.explanation}</p>
      {[...methods].map((method) => <p key={method} className='text-ink/75'>{method}</p>)}
      {partiallyMissing.length > 0 && (
        <p className='text-ink/75'>Unavailable for questions {partiallyMissing.map((question) => question.order_no).join(', ')}.</p>
      )}
      <p className='text-xs text-ink/75'>
        Weight {displayWeight(signal.weight)}
        {signal.effective_weight !== signal.weight && ` · Applied ${displayWeight(signal.effective_weight)}`}
      </p>
    </li>
  )
}

function CategoryCard({ name, category, legacyScore, questions }) {
  const score = category ? category.score : legacyScore
  const signals = Object.entries(category?.sub_scores ?? {})
  return (
    <article className='min-w-0 rounded-2xl border border-sand bg-white/65 p-5'>
      <h3 className='font-display text-xl font-semibold'>{assessmentCategoryLabel[name]}</h3>
      <p className={Number.isFinite(score) ? 'mt-2 font-display text-3xl font-semibold tabular-nums' : 'mt-2 text-sm font-semibold'}>
        {displayScore(score)}
      </p>
      <p className='mt-1 text-xs text-ink/75'>
        Weight {displayWeight(category?.weight)}
        {category && category.weight !== category.effective_weight && ` · Applied ${displayWeight(category.effective_weight)}`}
      </p>
      {signals.length > 0 && (
        <details className='group mt-4 border-t border-sand pt-3'>
          <summary className='flex cursor-pointer items-center justify-between gap-2 text-sm font-semibold text-moss marker:content-none'>
            How this was calculated
            <span aria-hidden='true' className='shrink-0 transition-transform group-open:rotate-45'>+</span>
          </summary>
          <ul className='mt-1 divide-y divide-sand'>
            {signals.map(([signalName, signal]) => (
              <SubScore key={signalName} name={signalName} signal={signal} categoryName={name} questions={questions} />
            ))}
          </ul>
        </details>
      )}
    </article>
  )
}

export default function ReportScores({ report, questions }) {
  return (
    <div className='space-y-7'>
      <OverallScore report={report} />
      <section aria-labelledby='category-scores'>
        <h2 id='category-scores' className='mb-3 font-display text-2xl font-semibold'>Category scores</h2>
        <div className='grid items-start gap-3 sm:grid-cols-2 lg:grid-cols-4'>
          {Object.keys(assessmentCategoryLabel).map((name) => (
            <CategoryCard
              key={name} name={name} category={report.details?.categories?.[name]}
              legacyScore={report[storedScore[name]]} questions={questions}
            />
          ))}
        </div>
      </section>
    </div>
  )
}
