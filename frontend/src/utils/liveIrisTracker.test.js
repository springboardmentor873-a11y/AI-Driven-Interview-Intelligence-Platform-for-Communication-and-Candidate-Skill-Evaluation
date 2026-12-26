import { describe, expect, it } from "vitest";
import {
  classifyIrisGaze,
  createLiveIrisStats,
  estimateFaceCentering,
  extractNormalizedGazeVector,
  recordLiveSample,
  smoothGazeVector,
  summarizeLiveIrisStats,
} from "./liveIrisTracker";

function makeLandmarks(leftIris, rightIris, count = 478) {
  const pts = Array.from({ length: count }, () => ({ x: 0.5, y: 0.5 }));
  if (count > 473) {
    // Left eye box: x in [0.30, 0.40], y in [0.40, 0.44]
    pts[33] = { x: 0.30, y: 0.42 };
    pts[133] = { x: 0.40, y: 0.42 };
    pts[159] = { x: 0.35, y: 0.40 };
    pts[145] = { x: 0.35, y: 0.44 };
    pts[468] = { x: leftIris[0], y: leftIris[1] };

    // Right eye box: x in [0.60, 0.70], y in [0.40, 0.44]
    pts[362] = { x: 0.60, y: 0.42 };
    pts[263] = { x: 0.70, y: 0.42 };
    pts[386] = { x: 0.65, y: 0.40 };
    pts[374] = { x: 0.65, y: 0.44 };
    pts[473] = { x: rightIris[0], y: rightIris[1] };
  }
  return pts;
}

describe("liveIrisTracker", () => {
  it("classifies centered iris landmarks as center and off-center as left/right", () => {
    const center = makeLandmarks([0.35, 0.42], [0.65, 0.42]);
    expect(classifyIrisGaze(center)).toBe("center");

    const left = makeLandmarks([0.31, 0.42], [0.61, 0.42]);
    expect(classifyIrisGaze(left)).toBe("left");

    const right = makeLandmarks([0.39, 0.42], [0.69, 0.42]);
    expect(classifyIrisGaze(right)).toBe("right");
  });

  it("returns invalid when iris landmarks are missing or out of bounds", () => {
    expect(classifyIrisGaze(makeLandmarks([0.35, 0.42], [0.65, 0.42], 468))).toBe("invalid");
    expect(classifyIrisGaze(makeLandmarks([0.95, 0.42], [0.65, 0.42], 478))).toBe("invalid");
  });

  it("estimates face centering from nose landmark", () => {
    const centered = makeLandmarks([0.35, 0.42], [0.65, 0.42]);
    expect(estimateFaceCentering(centered)).toEqual({
      centered: true,
      facePosition: "Centered",
    });

    centered[1] = { x: 0.2, y: 0.5 };
    expect(estimateFaceCentering(centered)).toEqual({
      centered: false,
      facePosition: "Left",
    });
  });

  it("tracks face not detected, multiple faces, low lighting, and long sessions without distorting gaze denominator", () => {
    const stats = createLiveIrisStats();

    // 20 frames looking toward screen (1s each)
    for (let i = 0; i < 20; i += 1) {
      recordLiveSample(stats, {
        faceCount: 1,
        lowLight: false,
        gazeDirection: "center",
        faceCentered: true,
        deltaSeconds: 1,
        irisEngineActive: true,
      });
    }
    // 10 frames looking away (1s each)
    for (let i = 0; i < 10; i += 1) {
      recordLiveSample(stats, {
        faceCount: 1,
        lowLight: false,
        gazeDirection: "left",
        faceCentered: true,
        deltaSeconds: 1,
        irisEngineActive: true,
      });
    }
    // 5 frames with face not detected, 3 with multiple faces, 2 with low light, 5 with invalid iris
    for (let i = 0; i < 5; i += 1) {
      recordLiveSample(stats, { faceCount: 0, lowLight: false, deltaSeconds: 1, irisEngineActive: true });
    }
    for (let i = 0; i < 3; i += 1) {
      recordLiveSample(stats, { faceCount: 2, lowLight: false, deltaSeconds: 1, irisEngineActive: true });
    }
    for (let i = 0; i < 2; i += 1) {
      recordLiveSample(stats, { faceCount: 1, lowLight: true, gazeDirection: "center", deltaSeconds: 1, irisEngineActive: true });
    }
    for (let i = 0; i < 5; i += 1) {
      recordLiveSample(stats, { faceCount: 1, lowLight: false, gazeDirection: "invalid", deltaSeconds: 1, irisEngineActive: true });
    }

    const summary = summarizeLiveIrisStats(stats);
    expect(summary.totalSamples).toBe(45);
    expect(summary.validIrisSamples).toBe(30); // 20 center + 10 left; excludes 5 no-face, 3 multi-face, 2 low-light, 5 invalid
    expect(summary.validTrackingDurationSeconds).toBe(30);
    expect(summary.timeLookingAtScreenSeconds).toBe(20);
    expect(summary.timeLookingAwaySeconds).toBe(10);
    expect(summary.lookingAtScreenPercentage).toBe(66.67);
    expect(summary.trackingAvailability).toBe("AVAILABLE");
    expect(summary.multipleFaceSamples).toBe(3);
    expect(summary.poorLightingSamples).toBe(2);
  });

  it("reports UNAVAILABLE or PARTIAL without fabricating gaze when iris tracking fails", () => {
    const stats = createLiveIrisStats();
    recordLiveSample(stats, { faceCount: 1, lowLight: false, gazeDirection: "invalid", deltaSeconds: 1 });
    const summary = summarizeLiveIrisStats(stats);
    expect(summary.eyeGazeSupported).toBe(false);
    expect(summary.lookingAtScreenPercentage).toBeNull();
    expect(summary.trackingAvailability).toBe("PARTIAL");
  });

  it("extracts normalized gaze vectors and smooths jitter with EMA", () => {
    const left = makeLandmarks([0.31, 0.42], [0.61, 0.42]);
    const vec = extractNormalizedGazeVector(left);
    expect(vec.valid).toBe(true);
    expect(vec.gazeDirection).toBe("left");
    expect(vec.x).toBeLessThan(0);

    const smoothed = smoothGazeVector({ x: 0, y: 0 }, vec, 0.4);
    expect(smoothed.x).toBeLessThan(0);
    expect(Math.abs(smoothed.x)).toBeLessThan(Math.abs(vec.x));
  });
});
