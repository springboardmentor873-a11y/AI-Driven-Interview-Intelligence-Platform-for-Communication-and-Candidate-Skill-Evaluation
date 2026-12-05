import { initializeFaceLandmarker } from "./faceLandmarkService";

async function testFaceLandmarker() {
  try {
    console.log("Initializing MediaPipe...");

    const landmarker = await initializeFaceLandmarker();

    console.log("SUCCESS: MediaPipe initialized.");
    console.log("Face Landmarker:", landmarker);
  } catch (error) {
    console.error("MediaPipe initialization failed:", error);
  }
}

testFaceLandmarker();