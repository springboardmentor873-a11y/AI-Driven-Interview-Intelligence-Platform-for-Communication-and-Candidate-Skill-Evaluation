// On-device face analysis with MediaPipe Face Landmarker.
// Video frames never leave the browser: only aggregate ratios are sent to the server.

const WASM = '/mediapipe/wasm'
const MODEL = import.meta.env.VITE_FACE_MODEL_URL || 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'

let landmarkerPromise = null
export function loadFaceLandmarker() {
  if (!landmarkerPromise) {
    landmarkerPromise = (async () => {
      // Loaded on demand: the vision runtime is only fetched when a camera interview starts.
      const { FaceLandmarker, FilesetResolver } = await import('@mediapipe/tasks-vision')
      const fileset = await FilesetResolver.forVisionTasks(WASM)
      const opts = (delegate) => ({
        baseOptions: { modelAssetPath: MODEL, delegate },
        runningMode: 'VIDEO', numFaces: 2, outputFaceBlendshapes: true,
      })
      try { return await FaceLandmarker.createFromOptions(fileset, opts('GPU')) }
      catch { return await FaceLandmarker.createFromOptions(fileset, opts('CPU')) }
    })().catch((e) => { landmarkerPromise = null; throw e })
  }
  return landmarkerPromise
}

export class VisionMeter {
  // Measures presence, orientation and gaze. Expression is recorded for information only and never scored.
  constructor(landmarker, video, { onSignal } = {}) {
    this.lm = landmarker
    this.video = video
    this.onSignal = onSignal
    this.timer = null
    this.reset()
  }

  reset() {
    this.frames = 0; this.present = 0; this.eye = 0; this.forward = 0
    this.awayRun = 0; this.awayFrames = 0; this.multiRun = 0; this.absentRun = 0
    this.expressions = {}
    this.last = { face: false, eyeContact: false, expression: 'neutral', faces: 0 }
  }

  start(fps = 4) {
    this.fps = fps
    this.stop()
    this.timer = setInterval(() => this.tick(), 1000 / fps)
  }

  stop() { if (this.timer) clearInterval(this.timer); this.timer = null }

  tick() {
    const v = this.video
    if (!v || v.readyState < 2) return
    let res
    try { res = this.lm.detectForVideo(v, performance.now()) } catch { return }
    this.frames++
    const faces = res.faceLandmarks?.length || 0
    this.multiRun = faces > 1 ? this.multiRun + 1 : 0
    if (this.multiRun === Math.round((this.fps || 4) * 2)) this.onSignal?.('multiple_faces')
    const lms = res.faceLandmarks?.[0]
    if (!lms) {
      this.absentRun += 1
      this.countAway()
      if (this.absentRun === (this.fps || 4) * 5) this.onSignal?.('face_absent')
      this.last = { face: false, eyeContact: false, expression: 'away', faces }
      return
    }
    this.absentRun = 0
    this.present++

    // Head pose from landmark geometry: nose tip relative to face edges and forehead/chin
    const nose = lms[1], left = lms[234], right = lms[454], top = lms[10], chin = lms[152]
    const yaw = (nose.x - left.x) / ((right.x - left.x) || 1)
    const pitch = (nose.y - top.y) / ((chin.y - top.y) || 1)
    const facing = yaw > 0.33 && yaw < 0.67 && pitch > 0.35 && pitch < 0.72
    if (facing) this.forward++

    const bs = {}
    for (const c of res.faceBlendshapes?.[0]?.categories || []) bs[c.categoryName] = c.score
    const g = (k) => bs[k] || 0
    const side = Math.max(g('eyeLookOutLeft'), g('eyeLookInLeft'), g('eyeLookOutRight'), g('eyeLookInRight'))
    const up = Math.max(g('eyeLookUpLeft'), g('eyeLookUpRight'))
    const down = Math.max(g('eyeLookDownLeft'), g('eyeLookDownRight'))
    const blink = Math.min(g('eyeBlinkLeft'), g('eyeBlinkRight')) > 0.6
    const eyeContact = facing && !blink && side < 0.5 && up < 0.5 && down < 0.62
    if (eyeContact) { this.eye++; this.awayRun = 0 } else this.countAway()

    // Informational only: never sent into any score (see the fairness section of the README)
    const smile = (g('mouthSmileLeft') + g('mouthSmileRight')) / 2
    let expression = 'neutral'
    if (smile > 0.4) expression = 'smiling'
    else if ((g('browDownLeft') + g('browDownRight')) / 2 > 0.45) expression = 'tense'
    else if (g('browInnerUp') > 0.5) expression = 'surprised'
    this.expressions[expression] = (this.expressions[expression] || 0) + 1
    this.last = { face: true, eyeContact, expression, faces }
  }

  countAway() {
    // A look-away (or leaving the frame) counts once it lasts 1.5 s, so blinks and glances do not count
    this.awayRun += 1
    const need = Math.ceil((this.fps || 4) * 1.5)
    if (this.awayRun === need) this.awayFrames += need
    else if (this.awayRun > need) this.awayFrames += 1
  }

  snapshot() {
    const f = this.frames || 1
    return {
      frames: this.frames,
      face_presence_ratio: +(this.present / f).toFixed(3),
      eye_contact_ratio: +(this.present ? this.eye / this.present : 0).toFixed(3),
      head_forward_ratio: +(this.present ? this.forward / this.present : 0).toFixed(3),
      lookaway_ratio: +Math.min(1, this.awayFrames / f).toFixed(3),
      expressions: this.expressions,
    }
  }
}
