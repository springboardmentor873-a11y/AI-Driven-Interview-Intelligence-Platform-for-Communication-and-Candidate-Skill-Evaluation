import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import api from '../api/client'
import { canViewAssessment } from '../api/assessment'
import { errorText } from '../api/errors'
import ReportAnswers from '../components/ReportAnswers'
import ReportFeedback from '../components/ReportFeedback'
import ReportScores from '../components/ReportScores'
import Shell from '../components/Shell'
import useAssessment from '../hooks/useAssessment'
import { categoryLabel, difficultyLabel } from '../labels'

const backLink = 'text-sm font-semibold text-moss underline underline-offset-4'

function ReportMessage({ error, children, retry }) {
  return (
    <div
      role={error ? 'alert' : 'status'}
      className={`rounded-2xl p-5 text-sm ${error ? 'bg-clay/10 text-ink' : 'bg-white/65 text-ink/75'}`}
    >
      <p>{children}</p>
      {retry && <button type='button' onClick={retry} className='btn-primary mt-3'>Retry</button>}
    </div>
  )
}

export default function InterviewReport() {
  const { id } = useParams()
  const [result, setResult] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const current = result?.id === id && result?.attempt === attempt ? result : null
  const session = current?.session
  const eligible = canViewAssessment(session)
  const assessment = useAssessment(eligible ? id : null, { existingOnly: session?.status === 'assessed' })

  useEffect(() => {
    const controller = new AbortController()
    api.get(`/interviews/${id}/`, { signal: controller.signal })
      .then(({ data }) => {
        if (!controller.signal.aborted) setResult({ id, attempt, session: data })
      })
      .catch((err) => {
        if (controller.signal.aborted) return
        const missing = err.response?.status === 404
        setResult({
          id, attempt, missing,
          error: missing ? 'We could not find this interview.' : errorText(err, 'We could not load the interview.'),
        })
      })
    return () => controller.abort()
  }, [attempt, id])

  const report = assessment.report
  const questions = report?.details?.questions ?? session?.questions?.map((question) => ({
    ...question, question_id: question.id,
  })) ?? []
  const subtitle = session && `${session.domain || categoryLabel[session.category]} practice · ${difficultyLabel[session.difficulty]}`

  return (
    <Shell
      title='Interview report'
      subtitle={subtitle}
      actions={session
        ? <Link to={`/interview/${id}`} className={backLink}>{eligible ? 'Back to summary' : 'Back to interview'}</Link>
        : <Link to='/candidate' className={backLink}>Back to dashboard</Link>}
    >
      {!current && <ReportMessage>Loading your interview...</ReportMessage>}
      {current?.error && (
        <ReportMessage error retry={current.missing ? undefined : () => setAttempt((value) => value + 1)}>
          {current.error}
        </ReportMessage>
      )}
      {session && !eligible && <ReportMessage>A report is available after you finish the interview with at least one answer.</ReportMessage>}
      {assessment.loading && <ReportMessage>Analysing your answers...</ReportMessage>}
      {assessment.error && <ReportMessage error retry={assessment.retry}>{assessment.error}</ReportMessage>}
      {report && (
        <div className='space-y-8'>
          <ReportScores report={report} questions={questions} />
          <div className='grid items-start gap-6 lg:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]'>
            <ReportAnswers questions={questions} fillerPhrases={session.filler_phrases ?? []} />
            <ReportFeedback report={report} questions={questions} />
          </div>
          {report.disclaimer && <p className='rounded-2xl border border-sand px-5 py-4 text-sm text-ink/80'>{report.disclaimer}</p>}
        </div>
      )}
    </Shell>
  )
}
