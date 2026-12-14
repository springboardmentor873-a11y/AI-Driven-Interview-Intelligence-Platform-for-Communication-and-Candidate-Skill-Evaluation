export const FACE_ANALYSIS = Object.freeze({
  intervalMs: 250,
  maxFrames: 600,
  eyeDirectionLimit: 0.4,
  headTurnLimitDegrees: 20,
  expressionLevel: 0.3,
})

const EYE_DIRECTIONS = [
  'eyeLookInLeft', 'eyeLookInRight', 'eyeLookOutLeft', 'eyeLookOutRight',
  'eyeLookUpLeft', 'eyeLookUpRight', 'eyeLookDownLeft', 'eyeLookDownRight',
]
const EXPRESSIONS = ['mouthSmileLeft', 'mouthSmileRight', 'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight']

function readBlendshapes(categories, names) {
  return names.map((name) => {
    const score = categories.find((entry) => entry.categoryName === name)?.score
    if (!Number.isFinite(score) || score < 0 || score > 1) throw new Error('Invalid face blendshape.')
    return score
  })
}

export function classifyFaceFrame(result) {
  if (!result.faceLandmarks.length) return { visible: false, lookingTowardCamera: false, expressionDetected: false }

  const matrix = result.facialTransformationMatrixes[0]
  const categories = result.faceBlendshapes[0]?.categories
  if (matrix?.rows !== 4 || matrix.columns !== 4 || matrix.data.length !== 16 || !Array.isArray(categories)) {
    throw new Error('Face analysis outputs are unavailable.')
  }
  const [x, y, z] = matrix.data.slice(8, 11)
  if (![x, y, z].every(Number.isFinite) || Math.hypot(x, y, z) === 0) throw new Error('Invalid head orientation.')

  // The face transform's forward axis tilts away from the camera when the head turns.
  const headTurn = Math.atan2(Math.hypot(x, y), z) * 180 / Math.PI
  const eyeDirection = Math.max(...readBlendshapes(categories, EYE_DIRECTIONS))
  const expression = Math.max(...readBlendshapes(categories, EXPRESSIONS))
  return {
    visible: true,
    lookingTowardCamera: eyeDirection <= FACE_ANALYSIS.eyeDirectionLimit && headTurn <= FACE_ANALYSIS.headTurnLimitDegrees,
    expressionDetected: expression >= FACE_ANALYSIS.expressionLevel,
  }
}

export function emptyFaceCounts() {
  return { analysed: 0, visible: 0, towardCamera: 0, expression: 0 }
}

export function addFaceFrame(counts, frame) {
  counts.analysed++
  if (frame.visible) counts.visible++
  if (frame.lookingTowardCamera) counts.towardCamera++
  if (frame.expressionDetected) counts.expression++
}

export function summarizeFaceCounts(counts) {
  if (!counts.analysed) return null
  const percent = (count) => Math.round((count / counts.analysed) * 10_000) / 100
  return {
    frames_analysed: counts.analysed,
    face_visible_percent: percent(counts.visible),
    eye_contact_percent: percent(counts.towardCamera),
    engagement_score: percent(counts.expression),
  }
}
