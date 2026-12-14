import assert from 'node:assert/strict'
import { test } from 'node:test'
import { addFaceFrame, classifyFaceFrame, emptyFaceCounts, summarizeFaceCounts } from '../src/faceMetrics.js'

function detectedFace({ eyeDirection = 0.1, smile = 0, raisedBrow = 0, tilted = false } = {}) {
  const eyeNames = [
    'eyeLookInLeft', 'eyeLookInRight', 'eyeLookOutLeft', 'eyeLookOutRight',
    'eyeLookUpLeft', 'eyeLookUpRight', 'eyeLookDownLeft', 'eyeLookDownRight',
  ]
  return {
    faceLandmarks: [[]],
    faceBlendshapes: [{
      categories: [
        ...eyeNames.map((categoryName) => ({ categoryName, score: eyeDirection })),
        { categoryName: 'mouthSmileLeft', score: smile },
        { categoryName: 'mouthSmileRight', score: smile },
        { categoryName: 'browInnerUp', score: raisedBrow },
        { categoryName: 'browOuterUpLeft', score: raisedBrow },
        { categoryName: 'browOuterUpRight', score: raisedBrow },
      ],
    }],
    facialTransformationMatrixes: [{
      rows: 4, columns: 4,
      data: tilted
        ? [0.8, 0, -0.6, 0, 0, 1, 0, 0, 0.6, 0, 0.8, 0, 0, 0, 0, 1]
        : [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
    }],
  }
}

test('eye movement and head turn can independently rule out looking toward the camera', () => {
  assert.equal(classifyFaceFrame(detectedFace()).lookingTowardCamera, true)
  assert.equal(classifyFaceFrame(detectedFace({ eyeDirection: 0.8 })).lookingTowardCamera, false)
  assert.equal(classifyFaceFrame(detectedFace({ tilted: true })).lookingTowardCamera, false)
})

test('the expression indicator responds to smiling or raising brows', () => {
  assert.equal(classifyFaceFrame(detectedFace()).expressionDetected, false)
  assert.equal(classifyFaceFrame(detectedFace({ smile: 0.6 })).expressionDetected, true)
  assert.equal(classifyFaceFrame(detectedFace({ raisedBrow: 0.5 })).expressionDetected, true)
})

test('no samples produce no payload and sampled frames produce four numbers only', () => {
  const counts = emptyFaceCounts()
  assert.equal(summarizeFaceCounts(counts), null)
  addFaceFrame(counts, classifyFaceFrame({ faceLandmarks: [] }))
  addFaceFrame(counts, classifyFaceFrame(detectedFace({ smile: 0.6 })))
  addFaceFrame(counts, classifyFaceFrame(detectedFace({ tilted: true })))
  assert.deepEqual(summarizeFaceCounts(counts), {
    frames_analysed: 3, face_visible_percent: 66.67, eye_contact_percent: 33.33, engagement_score: 33.33,
  })
  assert.equal(summarizeFaceCounts(emptyFaceCounts()), null)
})

test('invalid model outputs are rejected so the interview can disable camera analysis', () => {
  const missingMatrix = detectedFace()
  missingMatrix.facialTransformationMatrixes = []
  assert.throws(() => classifyFaceFrame(missingMatrix), /outputs are unavailable/)

  const invalidScore = detectedFace()
  invalidScore.faceBlendshapes[0].categories[0].score = Number.NaN
  assert.throws(() => classifyFaceFrame(invalidScore), /Invalid face blendshape/)
})
