
import {
  FaceLandmarker,
  FilesetResolver,
} from "@mediapipe/tasks-vision";

let faceLandmarker: FaceLandmarker | null = null;
let initializationPromise: Promise<FaceLandmarker> | null = null;

export interface FacePositionResult {
  face_detected: boolean;
  camera_facing: boolean;
  message: string;
  leftHorizontal: number | null;
  rightHorizontal: number | null;
  leftVertical: number | null;
  rightVertical: number | null;
}

function createResult(
  faceDetected: boolean,
  cameraFacing: boolean,
  message: string,
  values: Partial<FacePositionResult> = {}
): FacePositionResult {
  return {
    face_detected: faceDetected,
    camera_facing: cameraFacing,
    message,
    leftHorizontal: null,
    rightHorizontal: null,
    leftVertical: null,
    rightVertical: null,
    ...values,
  };
}

export async function initializeFaceLandmarker(): Promise<FaceLandmarker> {
  if (faceLandmarker) return faceLandmarker;
  if (initializationPromise) return initializationPromise;

  initializationPromise = (async () => {
    const vision = await FilesetResolver.forVisionTasks(
      "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.2.3/wasm"
    );

    const landmarker = await FaceLandmarker.createFromOptions(vision, {
      baseOptions: {
        modelAssetPath:
          "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        delegate: "CPU",
      },
      runningMode: "VIDEO",
      numFaces: 1,
    });

    faceLandmarker = landmarker;
    return landmarker;
  })();

  try {
    return await initializationPromise;
  } catch (error) {
    initializationPromise = null;
    throw error;
  }
}

function getHorizontalPosition(
  irisX: number,
  outerX: number,
  innerX: number
): number | null {
  const minX = Math.min(outerX, innerX);
  const width = Math.abs(innerX - outerX);

  if (width < 0.001) return null;

  return (irisX - minX) / width;
}

function getVerticalPosition(
  irisY: number,
  upperY: number,
  lowerY: number
): number | null {
  const minY = Math.min(upperY, lowerY);
  const height = Math.abs(lowerY - upperY);

  if (height < 0.001) return null;

  return (irisY - minY) / height;
}

export function detectFacePosition(
  video: HTMLVideoElement,
  timestamp: number
): FacePositionResult {
  if (!faceLandmarker || video.readyState < 2) {
    return createResult(
      false,
      false,
      "Camera analysis is not ready."
    );
  }

  const result = faceLandmarker.detectForVideo(video, timestamp);
  const landmarks = result.faceLandmarks[0];

  if (!landmarks) {
    return createResult(false, false, "No face detected.");
  }

  if (landmarks.length < 478) {
    return createResult(
      true,
      false,
      "Eye tracking landmarks are unavailable."
    );
  }

  const leftOuter = landmarks[33];
  const leftInner = landmarks[133];
  const leftUpper = landmarks[159];
  const leftLower = landmarks[145];

  const rightOuter = landmarks[362];
  const rightInner = landmarks[263];
  const rightUpper = landmarks[386];
  const rightLower = landmarks[374];

  // Iris centre landmarks.
  const leftIris = landmarks[468];
  const rightIris = landmarks[473];

  const leftHorizontal = getHorizontalPosition(
    leftIris.x,
    leftOuter.x,
    leftInner.x
  );

  const rightHorizontal = getHorizontalPosition(
    rightIris.x,
    rightOuter.x,
    rightInner.x
  );

  const leftVertical = getVerticalPosition(
    leftIris.y,
    leftUpper.y,
    leftLower.y
  );

  const rightVertical = getVerticalPosition(
    rightIris.y,
    rightUpper.y,
    rightLower.y
  );

  if (
    leftHorizontal === null ||
    rightHorizontal === null ||
    leftVertical === null ||
    rightVertical === null
  ) {
    return createResult(
      true,
      false,
      "Eye tracking is uncertain."
    );
  }

  const horizontalDifference = Math.abs(
    leftHorizontal - rightHorizontal
  );

  const verticalDifference = Math.abs(
    leftVertical - rightVertical
  );

  const values = {
    leftHorizontal,
    rightHorizontal,
    leftVertical,
    rightVertical,
  };

  if (
    horizontalDifference > 0.25 ||
    verticalDifference > 0.30
  ) {
    return createResult(
      true,
      false,
      "Eye tracking is uncertain.",
      values
    );
  }

  const horizontalGaze =
    (leftHorizontal + rightHorizontal) / 2;

  const verticalGaze =
    (leftVertical + rightVertical) / 2;

  const gazeCentered =
    horizontalGaze >= 0.30 &&
    horizontalGaze <= 0.70 &&
    verticalGaze >= 0.20 &&
    verticalGaze <= 0.80;

  return createResult(
    true,
    gazeCentered,
    gazeCentered
      ? "Gaze appears directed toward camera."
      : "Gaze appears away from camera.",
    values
  );
}

export function closeFaceLandmarker(): void {
  faceLandmarker?.close();
  faceLandmarker = null;
  initializationPromise = null;
}
