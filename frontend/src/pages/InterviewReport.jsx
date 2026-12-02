import { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import api from '../api';
import Navbar from '../components/Navbar';

function ScoreBar({ label, value, color = 'blue' }) {
  const num = Math.round(Number(value || 0));
  const barColors = {
    blue: 'bg-blue-600',
    emerald: 'bg-emerald-500',
    indigo: 'bg-indigo-600',
    amber: 'bg-amber-500',
    purple: 'bg-purple-600',
  };
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs font-medium text-slate-700">
        <span>{label}</span>
        <span className="font-bold text-slate-900">{num}%</span>
      </div>
      <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${barColors[color] || barColors.blue}`}
          style={{ width: `${Math.min(100, Math.max(0, num))}%` }}
        />
      </div>
    </div>
  );
}

export default function InterviewReport() {
  const { id } = useParams();
  const nav = useNavigate();

  const [user, setUser] = useState(null);
  const [session, setSession] = useState(null);
  const [evaluation, setEvaluation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [reEvaluating, setReEvaluating] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchReport = async () => {
      try {
        const [meRes, repRes] = await Promise.all([
          api.get('/auth/me/'),
          api.get(`/interviews/sessions/${id}/evaluation/`),
        ]);
        setUser(meRes.data);
        setSession(repRes.data.session);
        setEvaluation(repRes.data.evaluation);
      } catch (err) {
        setError(err.response?.data?.detail || 'Could not load AI assessment report.');
      } finally {
        setLoading(false);
      }
    };
    fetchReport();
  }, [id, nav]);

  const handleReEvaluate = async () => {
    setReEvaluating(true);
    try {
      const { data } = await api.post(`/interviews/sessions/${id}/evaluate/`);
      setSession(data);
      setEvaluation(data.evaluation);
    } catch {
      setError('Failed to re-evaluate session.');
    } finally {
      setReEvaluating(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <div className="text-center space-y-3">
          <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto"></div>
          <p className="text-sm font-medium text-slate-600">Loading AI Interview Assessment Report...</p>
        </div>
      </div>
    );
  }

  if (error || !evaluation || !session) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={user} />
        <div className="max-w-xl mx-auto mt-16 p-8 bg-white rounded-2xl border border-slate-200 text-center space-y-4">
          <h2 className="text-xl font-bold text-slate-900">Report Unavailable</h2>
          <p className="text-sm text-slate-600">{error || 'Evaluation has not been generated yet.'}</p>
          <Link to="/dashboard" className="inline-block px-5 py-2.5 bg-blue-600 text-white text-xs font-bold rounded-xl">
            Return to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  const ratingBadgeMap = {
    Excellent: 'bg-emerald-100 text-emerald-800 border-emerald-300',
    Good: 'bg-blue-100 text-blue-800 border-blue-300',
    Average: 'bg-amber-100 text-amber-800 border-amber-300',
    'Needs Improvement': 'bg-orange-100 text-orange-800 border-orange-300',
    Poor: 'bg-rose-100 text-rose-800 border-rose-300',
  };

  const timeline = session.monitoring_metrics?.timeline || [];
  const comm = evaluation.communication_breakdown || {};
  const conf = evaluation.confidence_breakdown || {};
  const tech = evaluation.technical_breakdown || {};
  const prof = evaluation.professionalism_breakdown || {};
  const emotionDist = conf.emotion_distribution || {};
  const fillerMap = comm.filler_words_detected || {};

  return (
    <div className="min-h-screen bg-slate-50 pb-16">
      <Navbar user={user} />

      <main className="max-w-7xl mx-auto py-8 px-4 sm:px-6 lg:px-8 space-y-8">
        {/* Header Bar */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <span className="px-3 py-1 rounded-full text-xs font-semibold bg-indigo-100 text-indigo-800">
                Milestone 3 Assessment Report
              </span>
              <span className="text-xs text-slate-500">
                Session #{session.id} • {new Date(evaluation.evaluated_at).toLocaleString()}
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
              {session.target_role} — Performance Evaluation
            </h1>
            <p className="text-sm text-slate-500 capitalize">
              {session.interview_type} Round • {session.difficulty} Difficulty • {session.total_questions} Questions
            </p>
          </div>

          <div className="flex flex-wrap gap-2 print:hidden">
            <button
              onClick={handleReEvaluate}
              disabled={reEvaluating}
              className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 text-xs font-semibold transition cursor-pointer disabled:opacity-50"
            >
              {reEvaluating ? 'Re-analyzing...' : 'Re-Run AI Scoring'}
            </button>
            <button
              onClick={() => {
                const payload = JSON.stringify({ session, evaluation }, null, 2);
                const blob = new Blob([payload], { type: 'application/json' });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `smarthire_report_session_${session.id}.json`;
                a.click();
                URL.revokeObjectURL(url);
              }}
              className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 text-xs font-semibold transition cursor-pointer"
            >
              Download JSON Report
            </button>
            <button
              onClick={() => window.print()}
              className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 text-xs font-semibold transition cursor-pointer"
            >
              Print / Save PDF
            </button>
            <Link
              to="/interview/setup"
              className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold shadow-sm transition"
            >
              + New Practice Session
            </Link>
          </div>
        </div>

        {/* Overall Score Hero Card */}
        <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200 shadow-sm grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-4 flex flex-col items-center text-center border-b lg:border-b-0 lg:border-r border-slate-100 pb-6 lg:pb-0 lg:pr-6">
            <div className="relative w-36 h-36 rounded-full flex items-center justify-center bg-slate-50 border-8 border-blue-600 shadow-inner">
              <div>
                <div className="text-4xl font-black text-slate-900">{evaluation.overall_score}</div>
                <div className="text-[11px] font-semibold text-slate-500">OUT OF 100</div>
              </div>
            </div>
            <span
              className={`mt-4 px-4 py-1.5 rounded-full text-xs font-bold border ${
                ratingBadgeMap[evaluation.performance_rating] || ratingBadgeMap.Average
              }`}
            >
              {evaluation.performance_rating}
            </span>
            <p className="mt-2 text-[11px] text-slate-400">
              Weighted: Comm (30%) + Conf (25%) + Tech (30%) + Prof (15%)
            </p>
          </div>

          <div className="lg:col-span-8 space-y-5">
            <div>
              <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 mb-1.5">
                AI Executive Summary
              </h2>
              <p className="text-slate-800 text-sm leading-relaxed">
                {evaluation.executive_summary}
              </p>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-2">
              <div className="bg-blue-50/70 p-4 rounded-2xl border border-blue-100">
                <div className="text-[11px] font-semibold text-blue-700">Communication (30%)</div>
                <div className="text-2xl font-black text-slate-900 mt-1">{evaluation.communication_score}%</div>
              </div>
              <div className="bg-emerald-50/70 p-4 rounded-2xl border border-emerald-100">
                <div className="text-[11px] font-semibold text-emerald-700">Confidence (25%)</div>
                <div className="text-2xl font-black text-slate-900 mt-1">{evaluation.confidence_score}%</div>
              </div>
              <div className="bg-indigo-50/70 p-4 rounded-2xl border border-indigo-100">
                <div className="text-[11px] font-semibold text-indigo-700">Technical (30%)</div>
                <div className="text-2xl font-black text-slate-900 mt-1">{evaluation.technical_relevance_score}%</div>
              </div>
              <div className="bg-purple-50/70 p-4 rounded-2xl border border-purple-100">
                <div className="text-[11px] font-semibold text-purple-700">Professionalism (15%)</div>
                <div className="text-2xl font-black text-slate-900 mt-1">{evaluation.professionalism_score}%</div>
              </div>
            </div>
          </div>
        </div>

        {/* 4 Assessment Rubric Parameter Breakdowns */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* 1. Communication Analysis */}
          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="font-bold text-slate-900">1. Speech & Communication Analysis</h3>
                <p className="text-xs text-slate-500">Weight: 30% • Speech-to-Text & Fluency</p>
              </div>
              <span className="text-lg font-black text-blue-600">{evaluation.communication_score}%</span>
            </div>

            <div className="space-y-3">
              <ScoreBar label="Speech Clarity" value={comm.speech_clarity} color="blue" />
              <ScoreBar label="Grammar Quality" value={comm.grammar_quality} color="blue" />
              <ScoreBar label="Filler-Word Control" value={comm.filler_word_frequency} color="blue" />
              <ScoreBar label={`Speaking Pace (${comm.average_wpm || 0} WPM)`} value={comm.speaking_pace} color="blue" />
              <ScoreBar label="Pronunciation Evaluation" value={comm.pronunciation_evaluation} color="blue" />
              <ScoreBar label="Response Completeness" value={comm.response_completeness} color="blue" />
            </div>

            <div className="bg-slate-50 p-3 rounded-xl border border-slate-200/80 text-xs space-y-1.5">
              <div className="flex justify-between font-semibold text-slate-700">
                <span>Total Words: {comm.total_words || 0}</span>
                <span>Total Filler Words: {comm.total_filler_words || 0}</span>
              </div>
              {Object.keys(fillerMap).length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {Object.entries(fillerMap).map(([word, count]) => (
                    <span key={word} className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-medium">
                      "{word}" ×{count}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* 2. Confidence, Eye-Contact & Emotion Monitoring */}
          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="font-bold text-slate-900">2. Emotion, Eye-Contact & Confidence</h3>
                <p className="text-xs text-slate-500">Weight: 25% • MediaPipe / OpenCV Vision</p>
              </div>
              <span className="text-lg font-black text-emerald-600">{evaluation.confidence_score}%</span>
            </div>

            <div className="space-y-3">
              <ScoreBar label="Eye-Contact Consistency" value={conf.eye_contact_consistency} color="emerald" />
              <ScoreBar label="Facial Engagement" value={conf.facial_engagement} color="emerald" />
              <ScoreBar label="Attention Level" value={conf.attention_level} color="emerald" />
              <ScoreBar label="Speaking Confidence" value={conf.speaking_confidence} color="emerald" />
              <ScoreBar label="Low Hesitation Score" value={conf.response_hesitation} color="emerald" />
            </div>

            <div className="bg-slate-50 p-3 rounded-xl border border-slate-200/80 text-xs space-y-2">
              <div className="flex justify-between font-semibold text-slate-700">
                <span>Dominant Emotion: {conf.dominant_emotion || 'Neutral'}</span>
                <span>Frames Monitored: {conf.frames_analyzed || 0}</span>
              </div>
              {Object.keys(emotionDist).length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(emotionDist).map(([emo, pct]) => (
                    <span key={emo} className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-medium">
                      {emo}: {pct}%
                    </span>
                  ))}
                </div>
              )}
              {conf.behavior_analysis && (
                <p className="text-slate-600 pt-1 border-t border-slate-200/80 leading-relaxed">
                  <strong>Behavior Analysis:</strong> {conf.behavior_analysis}
                </p>
              )}
            </div>
          </div>

          {/* 3. Technical Relevance */}
          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="font-bold text-slate-900">3. Technical Relevance & Domain Depth</h3>
                <p className="text-xs text-slate-500">Weight: 30% • Rubric & Accuracy</p>
              </div>
              <span className="text-lg font-black text-indigo-600">{evaluation.technical_relevance_score}%</span>
            </div>

            <div className="space-y-3">
              <ScoreBar label="Technical Accuracy" value={tech.technical_accuracy} color="indigo" />
              <ScoreBar label="Keyword Relevance" value={tech.keyword_relevance} color="indigo" />
              <ScoreBar label="Problem-Solving Ability" value={tech.problem_solving_ability} color="indigo" />
              <ScoreBar label="Domain Knowledge" value={tech.domain_knowledge} color="indigo" />
              <ScoreBar label="Answer Completeness" value={tech.answer_completeness} color="indigo" />
            </div>
          </div>

          {/* 4. Professionalism */}
          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="font-bold text-slate-900">4. Professionalism & Etiquette</h3>
                <p className="text-xs text-slate-500">Weight: 15% • Time & Structure</p>
              </div>
              <span className="text-lg font-black text-purple-600">{evaluation.professionalism_score}%</span>
            </div>

            <div className="space-y-3">
              <ScoreBar label="Time Management" value={prof.time_management} color="purple" />
              <ScoreBar label="Response Organization" value={prof.response_organization} color="purple" />
              <ScoreBar label="Professional Communication" value={prof.professional_communication} color="purple" />
              <ScoreBar label="Interview Etiquette" value={prof.interview_etiquette} color="purple" />
            </div>
          </div>
        </div>

        {/* Real-Time Eye Contact & Attention Timeline Graph */}
        {timeline.length > 1 && (
          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-bold text-slate-900">Behavioral Attention & Eye-Contact Timeline</h3>
                <p className="text-xs text-slate-500">Tracked across {timeline.length} sampled checkpoints during the session</p>
              </div>
              <div className="flex gap-4 text-xs font-medium">
                <span className="flex items-center gap-1.5 text-emerald-700">
                  <span className="w-3 h-1.5 bg-emerald-500 rounded-full inline-block"></span> Eye Contact
                </span>
                <span className="flex items-center gap-1.5 text-blue-700">
                  <span className="w-3 h-1.5 bg-blue-500 rounded-full inline-block"></span> Attention %
                </span>
              </div>
            </div>

            <div className="w-full h-44 bg-slate-50 rounded-xl border border-slate-100 p-3 flex items-end gap-1 overflow-x-auto">
              {timeline.map((pt, i) => (
                <div key={i} className="flex-1 min-w-[14px] h-full flex flex-col justify-end items-center gap-1 group relative">
                  <div className="w-full flex items-end justify-center gap-0.5 h-32">
                    <div
                      className="w-1.5 bg-emerald-500 rounded-t transition-all"
                      style={{ height: `${Math.max(4, pt.eye_contact)}%` }}
                      title={`t=${pt.t}s | Eye Contact: ${pt.eye_contact}%`}
                    />
                    <div
                      className="w-1.5 bg-blue-500 rounded-t transition-all"
                      style={{ height: `${Math.max(4, pt.attention)}%` }}
                      title={`t=${pt.t}s | Attention: ${pt.attention}% | Emotion: ${pt.emotion}`}
                    />
                  </div>
                  <span className="text-[9px] text-slate-400">{pt.t}s</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* AI Feedback & Coaching Insights */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-white rounded-2xl p-6 border border-emerald-200 shadow-sm space-y-3">
            <h3 className="font-bold text-emerald-800 flex items-center gap-2">
              <span>✓</span> Key Strengths
            </h3>
            <ul className="space-y-2 text-sm text-slate-700">
              {(evaluation.strengths || []).map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-emerald-500 font-bold">•</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="bg-white rounded-2xl p-6 border border-rose-200 shadow-sm space-y-3">
            <h3 className="font-bold text-rose-800 flex items-center gap-2">
              <span>!</span> Weaknesses & Gaps Identified
            </h3>
            <ul className="space-y-2 text-sm text-slate-700">
              {(evaluation.weaknesses || []).map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-rose-500 font-bold">•</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-3">
            <h3 className="font-bold text-slate-900">Actionable Improvement Suggestions</h3>
            <ul className="space-y-2 text-sm text-slate-700">
              {(evaluation.improvement_suggestions || []).map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-blue-600 font-bold">{idx + 1}.</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-3">
            <h3 className="font-bold text-slate-900">Targeted Practice Recommendations</h3>
            <ul className="space-y-2 text-sm text-slate-700">
              {(evaluation.practice_recommendations || []).map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-indigo-600 font-bold">→</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Learning Resources */}
        {evaluation.learning_resources && evaluation.learning_resources.length > 0 && (
          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
            <h3 className="font-bold text-slate-900">Recommended Learning Resources</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {evaluation.learning_resources.map((res, idx) => (
                <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  {typeof res === 'string' ? (
                    <p className="text-sm font-medium text-slate-800">{res}</p>
                  ) : (
                    <>
                      <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-blue-100 text-blue-800">
                        {res.resource_type || 'Resource'}
                      </span>
                      <div className="font-bold text-sm text-slate-900 pt-1">{res.title}</div>
                      {res.topic && <div className="text-xs text-indigo-600 font-medium">{res.topic}</div>}
                      {res.description && <p className="text-xs text-slate-600 pt-1">{res.description}</p>}
                    </>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Session Video Recording Playback */}
        {session.recording_file && (
          <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-slate-900">Recorded Interview Session Video</h3>
              <span className="text-xs text-slate-500">Webcam + Audio Archive</span>
            </div>
            <video
              controls
              src={
                session.recording_file.startsWith('http')
                  ? session.recording_file
                  : `http://localhost:8000${session.recording_file}`
              }
              className="w-full max-w-2xl rounded-xl border border-slate-200 bg-black aspect-video"
            />
          </div>
        )}

        {/* Question-by-Question AI Critique */}
        <div className="space-y-4">
          <h2 className="text-xl font-bold text-slate-900">Question-by-Question Deep Evaluation</h2>
          <div className="space-y-4">
            {(session.questions || []).map((q) => {
              const qe = q.question_evaluation || {};
              const sa = q.speech_analysis || {};
              return (
                <div key={q.id} className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                    <div className="flex items-center gap-2">
                      <span className="px-2.5 py-1 rounded-lg bg-slate-900 text-white text-xs font-bold">
                        Q{q.order}
                      </span>
                      <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700 capitalize font-medium">
                        {q.question_type}
                      </span>
                      <span className="text-xs text-slate-500">
                        Time: {q.time_taken_seconds}s
                      </span>
                    </div>

                    <div className="flex flex-wrap gap-2 text-xs font-bold">
                      <span className="px-2.5 py-1 rounded-lg bg-indigo-50 text-indigo-700">
                        Technical: {qe.technical_score ?? 0}%
                      </span>
                      <span className="px-2.5 py-1 rounded-lg bg-blue-50 text-blue-700">
                        Comm: {qe.communication_score ?? sa.communication_score ?? 0}%
                      </span>
                      {sa.wpm > 0 && (
                        <span className="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700">
                          {sa.wpm} WPM • {sa.filler_count || 0} Fillers
                        </span>
                      )}
                    </div>
                  </div>

                  <p className="font-semibold text-slate-900 text-base">{q.question_text}</p>

                  <div className="bg-slate-50 p-4 rounded-xl border border-slate-200/80 space-y-2">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 block">
                      Candidate Transcript / Answer
                    </span>
                    <p className="text-sm text-slate-800 whitespace-pre-wrap">
                      {q.transcript || q.candidate_answer || 'No response recorded (Skipped).'}
                    </p>
                    {q.audio_file && (
                      <audio
                        controls
                        src={q.audio_file.startsWith('http') ? q.audio_file : `http://localhost:8000${q.audio_file}`}
                        className="w-full max-w-md h-8 mt-2"
                      />
                    )}
                    {Array.isArray(sa.grammar_issues) && sa.grammar_issues.length > 0 && (
                      <div className="text-xs text-amber-800 bg-amber-50 p-2 rounded-lg border border-amber-200 mt-2">
                        <strong>Grammar Notes:</strong> {sa.grammar_issues.join(' • ')}
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                    <div className="p-3 rounded-xl bg-emerald-50/70 border border-emerald-200 space-y-1">
                      <span className="font-bold text-emerald-800">Covered Concepts</span>
                      {(qe.matched_key_points || []).length > 0 ? (
                        <ul className="list-disc list-inside text-emerald-900">
                          {qe.matched_key_points.map((pt, i) => <li key={i}>{pt}</li>)}
                        </ul>
                      ) : (
                        <p className="text-slate-500 italic">None explicitly detected.</p>
                      )}
                    </div>
                    <div className="p-3 rounded-xl bg-amber-50/70 border border-amber-200 space-y-1">
                      <span className="font-bold text-amber-800">Missed / Strengthen Next Time</span>
                      {(qe.missing_key_points || []).length > 0 ? (
                        <ul className="list-disc list-inside text-amber-900">
                          {qe.missing_key_points.map((pt, i) => <li key={i}>{pt}</li>)}
                        </ul>
                      ) : (
                        <p className="text-emerald-700 font-medium">All rubric concepts addressed!</p>
                      )}
                    </div>
                  </div>

                  {qe.feedback && (
                    <div className="text-sm text-slate-700 bg-blue-50/50 p-4 rounded-xl border border-blue-100 space-y-1">
                      <span className="text-xs font-bold text-blue-800 uppercase">AI Evaluator Feedback</span>
                      <p>{qe.feedback}</p>
                      {qe.improved_sample_answer && (
                        <p className="text-xs text-slate-600 pt-2 border-t border-blue-100 mt-2">
                          <strong>Model Reference Approach:</strong> {qe.improved_sample_answer}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </main>
    </div>
  );
}
