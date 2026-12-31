import { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import {
  Sparkles,
  Download,
  Printer,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  BookOpen,
  Video,
  Mic,
  Eye,
  Code2,
  Award,
  ArrowRight,
} from 'lucide-react';
import api from '../api';
import AppShell from '../components/AppShell';
import {
  AIBadge,
  LuminousButton,
  PageMotion,
  ComparisonBarChart,
  DistributionDonutChart,
} from '../components/LuminousUI';
import { RATING_STYLES } from '../theme/tokens';
import { tokenizeTranscriptWithFillers } from '../utils/highlightFillers';

function ScoreBar({ label, value, color = '#635BEB' }) {
  const num = Math.round(Number(value || 0));
  return (
    <div className="space-y-1.5">
      <div className="flex justify-between text-xs font-medium text-[#737B91]">
        <span>{label}</span>
        <span className="font-bold text-[#20243A] tabular-nums">{num}%</span>
      </div>
      <div className="w-full h-2 bg-[#F0EEFF] rounded-full overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-500"
          style={{ width: `${Math.min(100, Math.max(0, num))}%`, backgroundColor: color }}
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
      <div className="min-h-screen bg-[#F7F8FC] flex items-center justify-center">
        <div className="flex items-center gap-3 text-sm font-medium text-[#737B91]">
          <span className="w-4 h-4 rounded-full border-2 border-[#635BEB] border-t-transparent animate-spin" />
          Loading Luminous AI Assessment Report...
        </div>
      </div>
    );
  }

  if (error || !evaluation || !session) {
    return (
      <AppShell user={user} pageTitle="Assessment Report">
        <div className="max-w-xl mx-auto mt-12 luminous-card p-8 text-center space-y-4">
          <AlertCircle className="w-10 h-10 text-[#F47C88] mx-auto" />
          <h2 className="font-display text-xl font-bold text-[#20243A]">Report Unavailable</h2>
          <p className="text-sm text-[#737B91]">{error || 'Evaluation has not been generated yet.'}</p>
          <Link to="/dashboard">
            <LuminousButton variant="primary">Return to Dashboard</LuminousButton>
          </Link>
        </div>
      </AppShell>
    );
  }

  const rStyle = RATING_STYLES[evaluation.performance_rating] || RATING_STYLES.Average;
  const timeline = session.monitoring_metrics?.timeline || [];
  const comm = evaluation.communication_breakdown || {};
  const conf = evaluation.confidence_breakdown || {};
  const tech = evaluation.technical_breakdown || {};
  const prof = evaluation.professionalism_breakdown || {};
  const emotionDist = conf.emotion_distribution || {};
  const fillerMap = comm.filler_words_detected || {};

  const emotionSegments = Object.entries(emotionDist).map(([emo, pct], idx) => {
    const palette = ['#20BFA5', '#635BEB', '#38BDF8', '#7957E8', '#F5B94C', '#F47C88'];
    return {
      label: emo,
      value: Math.round(Number(pct || 0)),
      displayValue: `${pct}%`,
      color: palette[idx % palette.length],
    };
  });

  return (
    <AppShell user={user} pageTitle={`AI Report • ${session.target_role}`} tourKey="report" autoStartTour>
      <PageMotion className="space-y-7 pb-12">
        {/* Header Bar */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2.5 flex-wrap">
              <AIBadge tone="violet">AI Assessment Report</AIBadge>
              <span className="text-xs text-[#737B91] tabular-nums">
                Session #{session.id} • {new Date(evaluation.evaluated_at).toLocaleString()}
              </span>
            </div>
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#20243A] tracking-tight">
              {session.target_role} — Performance Evaluation
            </h1>
            <p className="text-sm text-[#737B91] capitalize tabular-nums">
              {session.interview_type} Round • {session.difficulty} Difficulty • {session.total_questions} Questions
            </p>
          </div>

          <div className="flex flex-wrap gap-2 print:hidden">
            <LuminousButton
              type="button"
              variant="secondary"
              loading={reEvaluating}
              icon={RefreshCw}
              onClick={handleReEvaluate}
            >
              {reEvaluating ? 'Re-analyzing...' : 'Re-Run Scoring'}
            </LuminousButton>
            <LuminousButton
              type="button"
              variant="secondary"
              icon={Download}
              onClick={() => {
                const headers = ['Question', 'Type', 'Time(s)', 'Technical(%)', 'Communication(%)', 'WPM', 'Fillers'];
                const rows = (session.questions || []).map((q) => {
                  const qe = q.question_evaluation || {};
                  const sa = q.speech_analysis || {};
                  return [
                    `Q${q.order}: "${(q.question_text || '').replace(/"/g, '""')}"`,
                    q.question_type,
                    q.time_taken_seconds,
                    qe.technical_score ?? 0,
                    qe.communication_score ?? sa.communication_score ?? 0,
                    sa.wpm ?? 0,
                    sa.filler_count ?? 0,
                  ].join(',');
                });
                const summaryRow = `Summary (${session.target_role}),${evaluation.performance_rating},Overall=${evaluation.overall_score}%,Tech=${evaluation.technical_relevance_score}%,Comm=${evaluation.communication_score}%,Conf=${evaluation.confidence_score}%,Prof=${evaluation.professionalism_score}%`;
                const csv = [headers.join(','), ...rows, summaryRow].join('\n');
                const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `interviewai_report_session_${session.id}.csv`;
                a.click();
                URL.revokeObjectURL(url);
              }}
            >
              CSV Export
            </LuminousButton>
            <LuminousButton
              type="button"
              variant="secondary"
              icon={Download}
              onClick={() => {
                const payload = JSON.stringify({ session, evaluation }, null, 2);
                const blob = new Blob([payload], { type: 'application/json' });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `interviewai_report_session_${session.id}.json`;
                a.click();
                URL.revokeObjectURL(url);
              }}
            >
              JSON Export
            </LuminousButton>
            <LuminousButton type="button" variant="secondary" icon={Printer} onClick={() => window.print()}>
              Print PDF
            </LuminousButton>
            <Link to="/interview/setup">
              <LuminousButton variant="primary" icon={ArrowRight}>
                New Session
              </LuminousButton>
            </Link>
          </div>
        </div>

        {/* Hero Assessment Summary Card */}
        <div data-tour="report-hero" className="luminous-ai-card p-6 sm:p-8 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-4 flex flex-col items-center text-center border-b lg:border-b-0 lg:border-r border-[#DFDBFF] pb-6 lg:pb-0 lg:pr-6">
            <div className="relative w-36 h-36 rounded-full flex items-center justify-center bg-white border-8 border-[#635BEB] shadow-[0_8px_24px_rgba(99,91,235,0.18)]">
              <div>
                <div className="font-display text-4xl font-extrabold text-[#20243A] tabular-nums">
                  {evaluation.overall_score}
                </div>
                <div className="text-[10px] font-bold text-[#737B91] tracking-wider uppercase">
                  Out of 100
                </div>
              </div>
            </div>
            <span
              className={`mt-4 inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full text-xs font-bold border ${rStyle.bg} ${rStyle.text} ${rStyle.border}`}
            >
              <span className={`w-2 h-2 rounded-full ${rStyle.dot}`} />
              {evaluation.performance_rating}
            </span>
            <p className="mt-2 text-[11px] text-[#737B91]">
              Comm (30%) + Conf (25%) + Tech (30%) + Prof (15%)
            </p>
          </div>

          <div className="lg:col-span-8 space-y-5">
            <div className="space-y-1.5">
              <h2 className="text-xs font-bold uppercase tracking-wider text-[#635BEB] flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5" />
                AI Executive Summary
              </h2>
              <p className="text-[#20243A] text-sm leading-relaxed">
                {evaluation.executive_summary}
              </p>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
              <div className="bg-white p-4 rounded-2xl border border-[#E8EAF2]">
                <div className="text-[11px] font-semibold text-[#635BEB]">Communication (30%)</div>
                <div className="text-2xl font-extrabold text-[#20243A] mt-1 tabular-nums">
                  {evaluation.communication_score}%
                </div>
              </div>
              <div className="bg-white p-4 rounded-2xl border border-[#E8EAF2]">
                <div className="text-[11px] font-semibold text-[#20BFA5]">Confidence (25%)</div>
                <div className="text-2xl font-extrabold text-[#20243A] mt-1 tabular-nums">
                  {evaluation.confidence_score}%
                </div>
              </div>
              <div className="bg-white p-4 rounded-2xl border border-[#E8EAF2]">
                <div className="text-[11px] font-semibold text-[#38BDF8]">Technical (30%)</div>
                <div className="text-2xl font-extrabold text-[#20243A] mt-1 tabular-nums">
                  {evaluation.technical_relevance_score}%
                </div>
              </div>
              <div className="bg-white p-4 rounded-2xl border border-[#E8EAF2]">
                <div className="text-[11px] font-semibold text-[#7957E8]">Professionalism (15%)</div>
                <div className="text-2xl font-extrabold text-[#20243A] mt-1 tabular-nums">
                  {evaluation.professionalism_score}%
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Visual Charts Row: Pillar Comparison Bar + Emotion Donut */}
        <div data-tour="report-charts" className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 luminous-card p-6 space-y-4">
            <div>
              <h3 className="font-display text-base font-bold text-[#20243A]">
                Pillar Benchmark Comparison
              </h3>
              <p className="text-xs text-[#737B91]">Relative performance across all four weighted rubric dimensions</p>
            </div>
            <ComparisonBarChart
              items={[
                { label: 'Communication', value: evaluation.communication_score, tone: 'indigo' },
                { label: 'Confidence', value: evaluation.confidence_score, tone: 'teal' },
                { label: 'Technical', value: evaluation.technical_relevance_score, tone: 'violet' },
                { label: 'Professionalism', value: evaluation.professionalism_score, tone: 'indigo' },
              ]}
            />
          </div>

          <div className="lg:col-span-5 luminous-card p-6 space-y-4">
            <div>
              <h3 className="font-display text-base font-bold text-[#20243A]">
                Observed Emotion Distribution
              </h3>
              <p className="text-xs text-[#737B91]">Captured via MediaPipe FaceLandmarker &amp; OpenCV</p>
            </div>
            <DistributionDonutChart
              centerLabel="Frames"
              centerValue={conf.frames_analyzed || 0}
              segments={emotionSegments}
            />
          </div>
        </div>

        {/* 4 Assessment Rubric Parameter Breakdowns */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="luminous-card p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#E8EAF2] pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center">
                  <Mic className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="font-display font-bold text-sm text-[#20243A]">Speech &amp; Communication</h3>
                  <p className="text-xs text-[#737B91]">Weight: 30% • Groq Whisper + Fluency</p>
                </div>
              </div>
              <span className="text-lg font-extrabold text-[#635BEB] tabular-nums">
                {evaluation.communication_score}%
              </span>
            </div>

            <div className="space-y-3">
              <ScoreBar label="Speech Clarity" value={comm.speech_clarity} color="#635BEB" />
              <ScoreBar label="Grammar Quality" value={comm.grammar_quality} color="#635BEB" />
              <ScoreBar label="Filler-Word Control" value={comm.filler_word_frequency} color="#7957E8" />
              <ScoreBar label={`Speaking Pace (${comm.average_wpm || 0} WPM)`} value={comm.speaking_pace} color="#38BDF8" />
              <ScoreBar label="Pronunciation Evaluation" value={comm.pronunciation_evaluation} color="#635BEB" />
              <ScoreBar label="Response Completeness" value={comm.response_completeness} color="#20BFA5" />
            </div>

            <div className="bg-[#F7F8FC] p-3.5 rounded-xl border border-[#E8EAF2] text-xs space-y-1.5">
              <div className="flex justify-between font-semibold text-[#20243A] tabular-nums">
                <span>Total Words: {comm.total_words || 0}</span>
                <span>Total Filler Words: {comm.total_filler_words || 0}</span>
              </div>
              {Object.keys(fillerMap).length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {Object.entries(fillerMap).map(([word, count]) => (
                    <span
                      key={word}
                      className="px-2 py-0.5 rounded-md bg-[#FFF7E6] text-[#B57B12] border border-[#FBE1A8] font-medium"
                    >
                      &quot;{word}&quot; ×{count}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="luminous-card p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#E8EAF2] pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#E6FAF6] text-[#20BFA5] flex items-center justify-center">
                  <Eye className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="font-display font-bold text-sm text-[#20243A]">Emotion, Gaze &amp; Confidence</h3>
                  <p className="text-xs text-[#737B91]">Weight: 25% • MediaPipe / OpenCV</p>
                </div>
              </div>
              <span className="text-lg font-extrabold text-[#20BFA5] tabular-nums">
                {evaluation.confidence_score}%
              </span>
            </div>

            <div className="space-y-3">
              <ScoreBar label="Eye-Contact Consistency" value={conf.eye_contact_consistency} color="#20BFA5" />
              <ScoreBar label="Facial Engagement" value={conf.facial_engagement} color="#20BFA5" />
              <ScoreBar label="Attention Level" value={conf.attention_level} color="#38BDF8" />
              <ScoreBar label="Speaking Confidence" value={conf.speaking_confidence} color="#635BEB" />
              <ScoreBar label="Low Hesitation Score" value={conf.response_hesitation} color="#20BFA5" />
            </div>

            <div className="bg-[#F7F8FC] p-3.5 rounded-xl border border-[#E8EAF2] text-xs space-y-2">
              <div className="flex justify-between font-semibold text-[#20243A] tabular-nums">
                <span>Dominant Emotion: {conf.dominant_emotion || 'Neutral'}</span>
                <span>Frames Monitored: {conf.frames_analyzed || 0}</span>
              </div>
              {conf.behavior_analysis && (
                <p className="text-[#737B91] pt-1.5 border-t border-[#E8EAF2] leading-relaxed">
                  <strong className="text-[#20243A]">Behavior Analysis:</strong> {conf.behavior_analysis}
                </p>
              )}
            </div>
          </div>

          <div className="luminous-card p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#E8EAF2] pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#ECFAFE] text-[#0E7490] flex items-center justify-center">
                  <Code2 className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="font-display font-bold text-sm text-[#20243A]">Technical Relevance</h3>
                  <p className="text-xs text-[#737B91]">Weight: 30% • Rubric &amp; Accuracy</p>
                </div>
              </div>
              <span className="text-lg font-extrabold text-[#635BEB] tabular-nums">
                {evaluation.technical_relevance_score}%
              </span>
            </div>

            <div className="space-y-3">
              <ScoreBar label="Technical Accuracy" value={tech.technical_accuracy} color="#635BEB" />
              <ScoreBar label="Keyword Relevance" value={tech.keyword_relevance} color="#38BDF8" />
              <ScoreBar label="Problem-Solving Ability" value={tech.problem_solving_ability} color="#7957E8" />
              <ScoreBar label="Domain Knowledge" value={tech.domain_knowledge} color="#635BEB" />
              <ScoreBar label="Answer Completeness" value={tech.answer_completeness} color="#20BFA5" />
            </div>
          </div>

          <div className="luminous-card p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-[#E8EAF2] pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-[#F0EEFF] text-[#7957E8] flex items-center justify-center">
                  <Award className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="font-display font-bold text-sm text-[#20243A]">Professionalism &amp; Etiquette</h3>
                  <p className="text-xs text-[#737B91]">Weight: 15% • Time &amp; Organization</p>
                </div>
              </div>
              <span className="text-lg font-extrabold text-[#7957E8] tabular-nums">
                {evaluation.professionalism_score}%
              </span>
            </div>

            <div className="space-y-3">
              <ScoreBar label="Time Management" value={prof.time_management} color="#7957E8" />
              <ScoreBar label="Response Organization" value={prof.response_organization} color="#635BEB" />
              <ScoreBar label="Professional Communication" value={prof.professional_communication} color="#38BDF8" />
              <ScoreBar label="Interview Etiquette" value={prof.interview_etiquette} color="#20BFA5" />
            </div>
          </div>
        </div>

        {/* Attention & Eye-Contact Timeline */}
        {timeline.length > 1 && (
          <div className="luminous-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-display font-bold text-base text-[#20243A]">
                  Attention &amp; Eye-Contact Timeline
                </h3>
                <p className="text-xs text-[#737B91] tabular-nums">
                  Sampled across {timeline.length} checkpoints during interview
                </p>
              </div>
              <div className="flex gap-4 text-xs font-semibold">
                <span className="flex items-center gap-1.5 text-[#128A76]">
                  <span className="w-3 h-1.5 bg-[#20BFA5] rounded-full inline-block" /> Eye Contact
                </span>
                <span className="flex items-center gap-1.5 text-[#635BEB]">
                  <span className="w-3 h-1.5 bg-[#635BEB] rounded-full inline-block" /> Attention %
                </span>
              </div>
            </div>

            <div className="w-full h-44 bg-[#F7F8FC] rounded-xl border border-[#E8EAF2] p-3 flex items-end gap-1.5 overflow-x-auto">
              {timeline.map((pt, i) => (
                <div key={i} className="flex-1 min-w-[14px] h-full flex flex-col justify-end items-center gap-1">
                  <div className="w-full flex items-end justify-center gap-0.5 h-32">
                    <div
                      className="w-1.5 bg-[#20BFA5] rounded-t"
                      style={{ height: `${Math.max(4, pt.eye_contact)}%` }}
                      title={`t=${pt.t}s | Eye Contact: ${pt.eye_contact}%`}
                    />
                    <div
                      className="w-1.5 bg-[#635BEB] rounded-t"
                      style={{ height: `${Math.max(4, pt.attention)}%` }}
                      title={`t=${pt.t}s | Attention: ${pt.attention}% | Emotion: ${pt.emotion}`}
                    />
                  </div>
                  <span className="text-[9px] text-[#9AA2B2] tabular-nums">{pt.t}s</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* AI Coaching Feedback */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="luminous-card p-6 border-l-4 border-l-[#20BFA5] space-y-3">
            <h3 className="font-display font-bold text-[#128A76] flex items-center gap-2 text-sm">
              <CheckCircle2 className="w-4 h-4" /> Key Strengths
            </h3>
            <ul className="space-y-2 text-sm text-[#20243A]">
              {(evaluation.strengths || []).map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-[#20BFA5] font-bold">•</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="luminous-card p-6 border-l-4 border-l-[#F47C88] space-y-3">
            <h3 className="font-display font-bold text-[#C24554] flex items-center gap-2 text-sm">
              <AlertCircle className="w-4 h-4" /> Weaknesses &amp; Gaps
            </h3>
            <ul className="space-y-2 text-sm text-[#20243A]">
              {(evaluation.weaknesses || []).map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-[#F47C88] font-bold">•</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="luminous-card p-6 space-y-3">
            <h3 className="font-display font-bold text-[#20243A] text-sm">
              Actionable Improvement Suggestions
            </h3>
            <ul className="space-y-2 text-sm text-[#737B91]">
              {(evaluation.improvement_suggestions || []).map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-[#635BEB] font-bold tabular-nums">{idx + 1}.</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="luminous-card p-6 space-y-3">
            <h3 className="font-display font-bold text-[#20243A] text-sm">
              Targeted Practice Recommendations
            </h3>
            <ul className="space-y-2 text-sm text-[#737B91]">
              {(evaluation.practice_recommendations || []).map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <ArrowRight className="w-4 h-4 text-[#635BEB] shrink-0 mt-0.5" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Learning Resources */}
        {evaluation.learning_resources && evaluation.learning_resources.length > 0 && (
          <div className="luminous-card p-6 space-y-4">
            <h3 className="font-display font-bold text-[#20243A] text-base flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-[#635BEB]" />
              Recommended Learning Resources
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {evaluation.learning_resources.map((res, idx) => (
                <div key={idx} className="p-4 rounded-xl bg-[#F7F8FC] border border-[#E8EAF2] space-y-1.5">
                  {typeof res === 'string' ? (
                    <p className="text-sm font-medium text-[#20243A]">{res}</p>
                  ) : (
                    <>
                      <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-[#F0EEFF] text-[#635BEB]">
                        {res.resource_type || 'Resource'}
                      </span>
                      <div className="font-bold text-sm text-[#20243A] pt-1">{res.title}</div>
                      {res.topic && <div className="text-xs text-[#635BEB] font-semibold">{res.topic}</div>}
                      {res.description && <p className="text-xs text-[#737B91] leading-relaxed">{res.description}</p>}
                    </>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Session Video Playback */}
        {session.recording_file && (
          <div className="luminous-card p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-[#20243A] flex items-center gap-2 text-base">
                <Video className="w-4 h-4 text-[#635BEB]" />
                Recorded Interview Session Video
              </h3>
              <span className="text-xs text-[#9AA2B2]">Webcam + Audio Archive</span>
            </div>
            <video
              controls
              src={
                session.recording_file.startsWith('http')
                  ? session.recording_file
                  : `http://localhost:8000${session.recording_file}`
              }
              className="w-full max-w-2xl rounded-xl border border-[#E8EAF2] bg-[#15172B] aspect-video"
            />
          </div>
        )}

        {/* Question-by-Question Deep Critique */}
        <div className="space-y-4">
          <h2 className="font-display text-xl font-bold text-[#20243A]">
            Question-by-Question Deep Evaluation
          </h2>
          <div className="space-y-4">
            {(session.questions || []).map((q) => {
              const qe = q.question_evaluation || {};
              const sa = q.speech_analysis || {};
              return (
                <div key={q.id} className="luminous-card p-6 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E8EAF2] pb-3">
                    <div className="flex items-center gap-2">
                      <span className="px-2.5 py-1 rounded-lg bg-[#15172B] text-white text-xs font-bold tabular-nums">
                        Q{q.order}
                      </span>
                      <span className="text-xs px-2.5 py-0.5 rounded-full bg-[#F0EEFF] text-[#635BEB] capitalize font-semibold">
                        {q.question_type}
                      </span>
                      <span className="text-xs text-[#737B91] tabular-nums">
                        Time: {q.time_taken_seconds}s
                      </span>
                    </div>

                    <div className="flex flex-wrap gap-2 text-xs font-bold tabular-nums">
                      <span className="px-2.5 py-1 rounded-lg bg-[#F0EEFF] text-[#635BEB]">
                        Technical: {qe.technical_score ?? 0}%
                      </span>
                      <span className="px-2.5 py-1 rounded-lg bg-[#E6FAF6] text-[#128A76]">
                        Comm: {qe.communication_score ?? sa.communication_score ?? 0}%
                      </span>
                      {sa.wpm > 0 && (
                        <span className="px-2.5 py-1 rounded-lg bg-[#F7F8FC] border border-[#E8EAF2] text-[#737B91]">
                          {sa.wpm} WPM • {sa.filler_count || 0} Fillers
                        </span>
                      )}
                    </div>
                  </div>

                  <p className="font-display font-semibold text-[#20243A] text-base">{q.question_text}</p>

                  <div className="bg-[#F7F8FC] p-4 rounded-xl border border-[#E8EAF2] space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-[#737B91] block">
                        Candidate Transcript / Answer
                      </span>
                      {(() => {
                        const rawText = q.transcript || q.candidate_answer || '';
                        const tokens = rawText
                          ? tokenizeTranscriptWithFillers(rawText, sa.filler_words || {})
                          : [];
                        const fillerHits = tokens.filter((t) => t.isFiller).length;
                        return fillerHits > 0 ? (
                          <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-[#B57B12] bg-[#FFF7E6] border border-[#FBE1A8] px-2 py-0.5 rounded-full tabular-nums">
                            <span className="w-2 h-2 rounded-full bg-[#F5B94C]" />
                            {fillerHits} filler{fillerHits === 1 ? '' : 's'} highlighted
                          </span>
                        ) : null;
                      })()}
                    </div>
                    <p className="text-sm text-[#20243A] whitespace-pre-wrap leading-relaxed">
                      {(() => {
                        const rawText = q.transcript || q.candidate_answer || '';
                        if (!rawText) return 'No response recorded (Skipped).';
                        return tokenizeTranscriptWithFillers(rawText, sa.filler_words || {}).map(
                          (seg, idx) =>
                            seg.isFiller ? (
                              <mark
                                key={idx}
                                title="Filler word detected — try a brief silent pause instead"
                                className="bg-[#FFF7E6] text-[#B57B12] border-b-2 border-[#F5B94C] px-1 rounded font-medium cursor-help"
                              >
                                {seg.text}
                              </mark>
                            ) : (
                              <span key={idx}>{seg.text}</span>
                            )
                        );
                      })()}
                    </p>
                    {q.audio_file && (
                      <audio
                        controls
                        src={q.audio_file.startsWith('http') ? q.audio_file : `http://localhost:8000${q.audio_file}`}
                        className="w-full max-w-md h-8 mt-2"
                      />
                    )}
                    {Array.isArray(sa.grammar_issues) && sa.grammar_issues.length > 0 && (
                      <div className="text-xs text-[#B57B12] bg-[#FFF7E6] p-2.5 rounded-lg border border-[#FBE1A8] mt-2">
                        <strong>Grammar Notes:</strong> {sa.grammar_issues.join(' • ')}
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                    <div className="p-3.5 rounded-xl bg-[#E6FAF6]/70 border border-[#A7EDE0] space-y-1">
                      <span className="font-bold text-[#128A76]">Covered Concepts</span>
                      {(qe.matched_key_points || []).length > 0 ? (
                        <ul className="list-disc list-inside text-[#20243A]">
                          {qe.matched_key_points.map((pt, i) => (
                            <li key={i}>{pt}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-[#737B91] italic">None explicitly detected.</p>
                      )}
                    </div>
                    <div className="p-3.5 rounded-xl bg-[#FFF7E6]/70 border border-[#FBE1A8] space-y-1">
                      <span className="font-bold text-[#B57B12]">Missed / Strengthen Next Time</span>
                      {(qe.missing_key_points || []).length > 0 ? (
                        <ul className="list-disc list-inside text-[#20243A]">
                          {qe.missing_key_points.map((pt, i) => (
                            <li key={i}>{pt}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-[#128A76] font-medium">All rubric concepts addressed!</p>
                      )}
                    </div>
                  </div>

                  {qe.feedback && (
                    <div className="text-sm text-[#20243A] bg-[#F0EEFF]/50 p-4 rounded-xl border border-[#DFDBFF] space-y-1.5">
                      <span className="text-xs font-bold text-[#635BEB] uppercase">AI Evaluator Feedback</span>
                      <p className="text-[#20243A]">{qe.feedback}</p>
                      {qe.improved_sample_answer && (
                        <p className="text-xs text-[#737B91] pt-2 border-t border-[#DFDBFF] mt-2">
                          <strong className="text-[#20243A]">Model Reference Approach:</strong>{' '}
                          {qe.improved_sample_answer}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </PageMotion>
    </AppShell>
  );
}
