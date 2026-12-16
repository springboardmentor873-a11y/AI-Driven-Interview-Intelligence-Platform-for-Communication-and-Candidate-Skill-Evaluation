import { z } from 'zod'

// Response contracts for the two busiest screens. Validation is shallow on purpose: it pins the fields the
// screens read, lets the server add fields freely, and turns a breaking change into a clear error.
const score = z.number().nullable().optional()
const iso = z.string().nullable().optional()

export const dashboardSchema = z.object({
  total_sessions: z.number(),
  pending_sessions: z.array(z.object({ id: z.number(), title: z.string(), status: z.string(), scheduled_at: iso, answered: z.number().optional(), total: z.number().optional() }).passthrough()),
  averages: z.record(z.string(), score),
  best_score: score,
  improvement: score,
  trend: z.array(z.object({ session_id: z.number().optional(), title: z.string().optional(), type: z.string().optional(), date: iso, overall: score }).passthrough()),
  skill_wise: z.array(z.object({ skill: z.string().nullable(), score: z.number(), answers: z.number() })),
  weak_area_prediction: z.array(z.object({ area: z.string(), key: z.string(), recent_average: z.number(), trend: z.string(), projected_next: z.number() }).passthrough()),
}).passthrough()

const answer = z.object({ scores: z.any().optional() }).passthrough().nullable()

export const reportSchema = z.object({
  session: z.object({ id: z.number(), title: z.string(), interview_type: z.string(), status: z.string() }).passthrough(),
  candidate: z.object({ id: z.number(), name: z.string() }).passthrough(),
  scores: z.object({ communication: score, confidence: score, technical: score, professionalism: score, overall: score, rating: z.string().nullable().optional() }),
  questions: z.array(z.object({ id: z.number(), text: z.string(), skipped: z.boolean().optional(), answer }).passthrough()),
  feedback: z.record(z.string(), z.any()),
  flags: z.record(z.string(), z.any()),
  overrides: z.array(z.any()),
}).passthrough()
