// MediaPipe 478-point FaceLandmarker indices (aligned with backend video_analysis_service.py)
const LEFT_EYE_OUTER = 33;
const LEFT_EYE_INNER = 133;
const LEFT_EYE_TOP = 159;
const LEFT_EYE_BOTTOM = 145;
const LEFT_IRIS_CENTER = 468;

const RIGHT_EYE_INNER = 362;
const RIGHT_EYE_OUTER = 263;
const RIGHT_EYE_TOP = 386;
const RIGHT_EYE_BOTTOM = 374;
const RIGHT_IRIS_CENTER = 473;

const NOSE_TIP = 1;

const CDN_WASM_URL =
  "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.22-rc.20250304/wasm";
const CDN_MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";

function normalizeEyeIris(landmarks, outerIdx, innerIdx, topIdx, bottomIdx, irisIdx) {
  const outer = landmarks[outerIdx];
  const inner = landmarks[innerIdx];
  const top = landmarks[topIdx];
  const bottom = landmarks[bottomIdx];
  const iris = landmarks[irisIdx];
  if (!outer || !inner || !top || !bottom || !iris) {
    return null;
  }
  const width = Math.abs(inner.x - outer.x);
  const height = Math.abs(bottom.y - top.y);
  if (width < 1e-4 || height < 1e-4) {
    return null;
  }
  const hRatio = (iris.x - Math.min(outer.x, inner.x)) / width;
  const vRatio = (iris.y - Math.min(top.y, bottom.y)) / height;
  if (hRatio < -0.2 || hRatio > 1.2 || vRatio < -0.2 || vRatio > 1.2) {
    return null;
  }
  return { hRatio, vRatio };
}

/**
 * Extract normalized pupil offset vector { x, y } in [-1, 1] and discrete
 * gazeDirection from 478-point MediaPipe FaceLandmarker landmarks.
 * Returns { x: 0, y: 0, gazeDirection: 'invalid', valid: false } when unavailable.
 */
export function extractNormalizedGazeVector(landmarks) {
  if (!Array.isArray(landmarks) || landmarks.length <= RIGHT_IRIS_CENTER) {
    return { x: 0, y: 0, gazeDirection: "invalid", valid: false };
  }
  const left = normalizeEyeIris(
    landmarks,
    LEFT_EYE_OUTER,
    LEFT_EYE_INNER,
    LEFT_EYE_TOP,
    LEFT_EYE_BOTTOM,
    LEFT_IRIS_CENTER,
  );
  const right = normalizeEyeIris(
    landmarks,
    RIGHT_EYE_INNER,
    RIGHT_EYE_OUTER,
    RIGHT_EYE_TOP,
    RIGHT_EYE_BOTTOM,
    RIGHT_IRIS_CENTER,
  );
  if (!left || !right) {
    return { x: 0, y: 0, gazeDirection: "invalid", valid: false };
  }

  const hAvg = (left.hRatio + right.hRatio) / 2.0;
  const vAvg = (left.vRatio + right.vRatio) / 2.0;
  const clamp = (val) => Math.max(-1, Math.min(1, Number(val.toFixed(3))));
  const x = clamp((hAvg - 0.5) * 2.5);
  const y = clamp((vAvg - 0.5) * 2.5);

  let gazeDirection = "off_center";
  if (
    left.hRatio >= 0.30 &&
    left.hRatio <= 0.70 &&
    right.hRatio >= 0.30 &&
    right.hRatio <= 0.70 &&
    left.vRatio >= 0.22 &&
    left.vRatio <= 0.78 &&
    right.vRatio >= 0.22 &&
    right.vRatio <= 0.78
  ) {
    gazeDirection = "center";
  } else if (hAvg < 0.30) {
    gazeDirection = "left";
  } else if (hAvg > 0.70) {
    gazeDirection = "right";
  } else if (vAvg < 0.22) {
    gazeDirection = "up";
  } else if (vAvg > 0.78) {
    gazeDirection = "down";
  }

  return { x, y, gazeDirection, valid: true };
}

/**
 * Exponential moving average (EMA) filter to smooth pupil coordinates and prevent jitter.
 */
export function smoothGazeVector(prev, next, alpha = 0.35) {
  const safePrev = prev || { x: 0, y: 0 };
  const safeNext = next || { x: 0, y: 0 };
  const a = Math.max(0.05, Math.min(1, alpha));
  return {
    x: Number((safePrev.x * (1 - a) + safeNext.x * a).toFixed(3)),
    y: Number((safePrev.y * (1 - a) + safeNext.y * a).toFixed(3)),
  };
}

/**
 * Classify approximate gaze direction ('center', 'left', 'right', 'up', 'down',
 * 'off_center', or 'invalid') from 478-point MediaPipe FaceLandmarker landmarks.
 */
export function classifyIrisGaze(landmarks) {
  return extractNormalizedGazeVector(landmarks).gazeDirection;
}

/**
 * Estimate face framing position ('Centered', 'Left', 'Right', 'High', 'Low')
 * from MediaPipe face landmarks.
 */
export function estimateFaceCentering(landmarks) {
  if (!Array.isArray(landmarks) || landmarks.length === 0) {
    return { centered: false, facePosition: "Unavailable" };
  }
  const anchor = landmarks[NOSE_TIP] || landmarks[0];
  if (!anchor || typeof anchor.x !== "number" || typeof anchor.y !== "number") {
    return { centered: false, facePosition: "Unavailable" };
  }
  const dx = anchor.x - 0.5;
  const dy = anchor.y - 0.5;
  const absX = Math.abs(dx);
  const absY = Math.abs(dy);
  const centered = absX < 0.20 && absY < 0.22;
  const facePosition = centered
    ? "Centered"
    : absX >= absY
      ? dx < 0
        ? "Left"
        : "Right"
      : dy < 0
        ? "High"
        : "Low";
  return { centered, facePosition };
}

export function createLiveIrisStats() {
  return {
    samples: 0,
    faceSamples: 0,
    multipleFaceSamples: 0,
    poorLightingSamples: 0,
    centeredFaceSamples: 0,
    validIrisSamples: 0,
    lookingAtScreenSamples: 0,
    lookingAwaySamples: 0,
    validTrackingDurationSeconds: 0,
    timeLookingAtScreenSeconds: 0,
    timeLookingAwaySeconds: 0,
    gazeDirectionCounts: {
      center: 0,
      left: 0,
      right: 0,
      up: 0,
      down: 0,
      off_center: 0,
    },
    irisEngineActive: false,
  };
}

/**
 * Update live tracking statistics from a single sampled frame.
 * Excludes missing/invalid tracking frames and severely dark frames from gaze denominators.
 */
export function recordLiveSample(
  stats,
  {
    faceCount = 0,
    lowLight = false,
    gazeDirection = "invalid",
    faceCentered = false,
    deltaSeconds = 1,
    irisEngineActive = false,
  },
) {
  const safeDelta = Math.max(0, Math.min(5, Number(deltaSeconds) || 0));
  stats.samples += 1;
  if (irisEngineActive) {
    stats.irisEngineActive = true;
  }
  if (lowLight) {
    stats.poorLightingSamples += 1;
  }
  if (faceCount === 1) {
    stats.faceSamples += 1;
    if (faceCentered) {
      stats.centeredFaceSamples += 1;
    }
    if (!lowLight && gazeDirection && gazeDirection !== "invalid") {
      stats.validIrisSamples += 1;
      stats.validTrackingDurationSeconds = Number(
        (stats.validTrackingDurationSeconds + safeDelta).toFixed(2),
      );
      stats.gazeDirectionCounts[gazeDirection] =
        (stats.gazeDirectionCounts[gazeDirection] || 0) + 1;
      if (gazeDirection === "center") {
        stats.lookingAtScreenSamples += 1;
        stats.timeLookingAtScreenSeconds = Number(
          (stats.timeLookingAtScreenSeconds + safeDelta).toFixed(2),
        );
      } else {
        stats.lookingAwaySamples += 1;
        stats.timeLookingAwaySeconds = Number(
          (stats.timeLookingAwaySeconds + safeDelta).toFixed(2),
        );
      }
    }
  } else if (faceCount > 1) {
    stats.multipleFaceSamples += 1;
  }
  return stats;
}

export function summarizeLiveIrisStats(stats) {
  const totalSamples = stats.samples || 0;
  const faceDetectionRate = totalSamples
    ? Number(((stats.faceSamples / totalSamples) * 100).toFixed(2))
    : 0;
  const irisTrackingSuccessRate = stats.faceSamples
    ? Number(((stats.validIrisSamples / stats.faceSamples) * 100).toFixed(2))
    : 0;
  const eyeGazeSupported = stats.validIrisSamples > 0;
  const lookingAtScreenPercentage = eyeGazeSupported
    ? Number(
        ((stats.lookingAtScreenSamples / stats.validIrisSamples) * 100).toFixed(2),
      )
    : null;
  const attentionPercentage = totalSamples
    ? Number(
        Math.max(
          0,
          ((stats.faceSamples - stats.multipleFaceSamples) / totalSamples) * 100,
        ).toFixed(2),
      )
    : 0;

  const gazeDirectionSummary = {};
  if (eyeGazeSupported) {
    for (const [dir, count] of Object.entries(stats.gazeDirectionCounts)) {
      if (count > 0) {
        gazeDirectionSummary[dir] = Number(
          ((count / stats.validIrisSamples) * 100).toFixed(1),
        );
      }
    }
  }

  const trackingAvailability = eyeGazeSupported
    ? "AVAILABLE"
    : stats.faceSamples > 0
      ? "PARTIAL"
      : "UNAVAILABLE";

  return {
    totalSamples,
    faceDetectionRate,
    irisTrackingSuccessRate,
    eyeGazeSupported,
    lookingAtScreenPercentage,
    attentionPercentage,
    validTrackingDurationSeconds: Number(
      stats.validTrackingDurationSeconds.toFixed(1),
    ),
    timeLookingAtScreenSeconds: Number(
      stats.timeLookingAtScreenSeconds.toFixed(1),
    ),
    timeLookingAwaySeconds: Number(stats.timeLookingAwaySeconds.toFixed(1)),
    validIrisSamples: stats.validIrisSamples,
    faceDetectedSamples: stats.faceSamples,
    multipleFaceSamples: stats.multipleFaceSamples,
    poorLightingSamples: stats.poorLightingSamples,
    gazeDirectionSummary,
    trackingAvailability,
  };
}

/**
 * Lazily initialize browser-side MediaPipe FaceLandmarker with local WASM/model
 * assets first, falling back to CDN if needed. Returns null if unsupported.
 */
export async function createBrowserFaceLandmarker() {
  try {
    const vision = await import("@mediapipe/tasks-vision");
    const { FilesetResolver, FaceLandmarker } = vision;
    if (!FilesetResolver || !FaceLandmarker) {
      return null;
    }

    let fileset;
    try {
      fileset = await FilesetResolver.forVisionTasks("/mediapipe/wasm");
    } catch {
      fileset = await FilesetResolver.forVisionTasks(CDN_WASM_URL);
    }

    try {
      return await FaceLandmarker.createFromOptions(fileset, {
        baseOptions: {
          modelAssetPath: "/mediapipe/face_landmarker.task",
          delegate: "GPU",
        },
        runningMode: "VIDEO",
        numFaces: 2,
      });
    } catch {
      try {
        return await FaceLandmarker.createFromOptions(fileset, {
          baseOptions: {
            modelAssetPath: "/mediapipe/face_landmarker.task",
            delegate: "CPU",
          },
          runningMode: "VIDEO",
          numFaces: 2,
        });
      } catch {
        return await FaceLandmarker.createFromOptions(fileset, {
          baseOptions: {
            modelAssetPath: CDN_MODEL_URL,
            delegate: "CPU",
          },
          runningMode: "VIDEO",
          numFaces: 2,
        });
      }
    }
  } catch {
    return null;
  }
}
