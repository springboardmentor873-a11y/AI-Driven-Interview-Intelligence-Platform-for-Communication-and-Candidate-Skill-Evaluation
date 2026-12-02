import { FaceLandmarker, FilesetResolver } from '@mediapipe/tasks-vision';

let cachedLandmarker = null;
let initPromise = null;

/**
 * Loads MediaPipe FaceLandmarker with blendshapes and facial transformation matrices
 * from locally staged /mediapipe/ assets (fast, offline-resilient, zero CORS issues).
 */
export async function getFaceLandmarker() {
  if (cachedLandmarker) return cachedLandmarker;
  if (initPromise) return initPromise;

  initPromise = (async () => {
    try {
      const vision = await FilesetResolver.forVisionTasks('/mediapipe/wasm');
      cachedLandmarker = await FaceLandmarker.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath: '/mediapipe/face_landmarker.task',
          delegate: 'GPU',
        },
        runningMode: 'VIDEO',
        numFaces: 1,
        outputFaceBlendshapes: true,
        outputFacialTransformationMatrixes: true,
      });
      return cachedLandmarker;
    } catch (gpuErr) {
      try {
        const vision = await FilesetResolver.forVisionTasks('/mediapipe/wasm');
        cachedLandmarker = await FaceLandmarker.createFromOptions(vision, {
          baseOptions: {
            modelAssetPath: '/mediapipe/face_landmarker.task',
            delegate: 'CPU',
          },
          runningMode: 'VIDEO',
          numFaces: 1,
          outputFaceBlendshapes: true,
          outputFacialTransformationMatrixes: true,
        });
        return cachedLandmarker;
      } catch (cpuErr) {
        console.warn('MediaPipe FaceLandmarker init unavailable, falling back to backend OpenCV CV:', cpuErr);
        return null;
      }
    }
  })();

  return initPromise;
}

/**
 * Analyzes a single video frame using MediaPipe FaceLandmarker blendshapes + 4x4 head pose matrix.
 * Returns { face_detected, eye_contact, attention, engagement, emotion, confidence, gazeOffset, yaw, pitch }
 */
export function analyzeVideoFrameWithMediaPipe(landmarker, videoEl, timestampMs) {
  if (!landmarker || !videoEl || videoEl.readyState < 2 || videoEl.videoWidth === 0) {
    return null;
  }

  let results;
  try {
    results = landmarker.detectForVideo(videoEl, timestampMs);
  } catch {
    return null;
  }

  if (!results?.faceLandmarks || results.faceLandmarks.length === 0) {
    return {
      face_detected: false,
      eye_contact: false,
      attention: 10,
      engagement: 15,
      emotion: 'No Face Detected',
      confidence: 20,
      yaw: 0,
      pitch: 0,
    };
  }

  // Blendshape lookup map
  const blend = {};
  const cats = results.faceBlendshapes?.[0]?.categories || [];
  for (const c of cats) {
    blend[c.categoryName] = c.score;
  }

  // Head pose from 4x4 facial transformation matrix
  let yawDeg = 0;
  let pitchDeg = 0;
  const mat = results.facialTransformationMatrixes?.[0]?.data;
  if (mat && mat.length >= 16) {
    // Standard rotation submatrix extraction (column-major in MediaPipe)
    const r02 = mat[8];
    const r12 = mat[9];
    const r22 = mat[10];
    yawDeg = Math.atan2(r02, r22) * (180 / Math.PI);
    pitchDeg = Math.asin(-Math.max(-1, Math.min(1, r12))) * (180 / Math.PI);
  }

  // Fallback face-centering check via nose tip landmark (#1)
  const nose = results.faceLandmarks[0][1];
  const centerDist = nose ? Math.hypot(nose.x - 0.5, nose.y - 0.5) : 0.2;

  // Eye gaze deviation blendshapes
  const lookHoriz = Math.max(
    blend.eyeLookInLeft || 0,
    blend.eyeLookOutLeft || 0,
    blend.eyeLookInRight || 0,
    blend.eyeLookOutRight || 0
  );
  const lookVert = Math.max(
    blend.eyeLookUpLeft || 0,
    blend.eyeLookDownLeft || 0,
    blend.eyeLookUpRight || 0,
    blend.eyeLookDownRight || 0
  );
  const gazeDeviation = Math.max(lookHoriz, lookVert);

  const headCentered = Math.abs(yawDeg) < 22 && Math.abs(pitchDeg) < 18 && centerDist < 0.35;
  const gazeCentered = gazeDeviation < 0.42;
  const eyeContact = headCentered && gazeCentered;

  // Attention score (0-100)
  const headPenalty = (Math.abs(yawDeg) * 1.4) + (Math.abs(pitchDeg) * 1.4);
  const attention = Math.round(Math.max(25, Math.min(100, 100 - headPenalty - centerDist * 30)));

  // Emotion & expressiveness blendshapes
  const smileScore = ((blend.mouthSmileLeft || 0) + (blend.mouthSmileRight || 0)) / 2;
  const browDown = ((blend.browDownLeft || 0) + (blend.browDownRight || 0)) / 2;
  const browUp = blend.browInnerUp || 0;
  const frownScore = ((blend.mouthFrownLeft || 0) + (blend.mouthFrownRight || 0)) / 2;
  const mouthPress = ((blend.mouthPressLeft || 0) + (blend.mouthPressRight || 0)) / 2;
  const jawOpen = blend.jawOpen || 0;
  const eyeWide = ((blend.eyeWideLeft || 0) + (blend.eyeWideRight || 0)) / 2;

  let emotion = 'Neutral';
  if (smileScore > 0.25) {
    emotion = 'Happy';
  } else if (eyeWide > 0.32 && browUp > 0.3) {
    emotion = 'Surprised';
  } else if (browDown > 0.35 || mouthPress > 0.38 || frownScore > 0.32) {
    emotion = 'Nervous';
  } else if (eyeContact && attention >= 75) {
    emotion = browUp > 0.12 || jawOpen > 0.08 ? 'Confident' : 'Focused';
  }

  // Facial engagement (0-100): healthy animation/speaking/smiling + looking at interviewer
  const expressiveness = Math.min(30, (smileScore * 35 + jawOpen * 25 + browUp * 15));
  const gazeBonus = eyeContact ? 48 : 20;
  const engagement = Math.round(Math.max(30, Math.min(98, gazeBonus + expressiveness + (attention * 0.2))));

  const confidence = Math.round(
    (eyeContact ? 45 : 18) +
    (attention * 0.3) +
    (emotion === 'Nervous' ? 8 : 22)
  );

  return {
    face_detected: true,
    eye_contact: eyeContact,
    attention,
    engagement,
    emotion,
    confidence: Math.min(100, confidence),
    yaw: Math.round(yawDeg),
    pitch: Math.round(pitchDeg),
  };
}
