
import { useEffect, useRef, useState } from "react";
import {
  initializeFaceLandmarker,
  detectFacePosition,
  closeFaceLandmarker,
} from "../services/faceLandmarkService";

function FaceLandmarkTest() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const animationRef = useRef<number | null>(null);
  const lastTimestampRef = useRef(-1);

  const [status, setStatus] = useState("Initializing...");
  const [message, setMessage] = useState("Please wait.");
  const [cameraReady, setCameraReady] = useState(false);

  useEffect(() => {
    let active = true;

    const startTest = async () => {
      try {
        setStatus("Loading face detection model...");
        await initializeFaceLandmarker();

        if (!active) return;

        setStatus("Requesting camera permission...");

        const stream = await navigator.mediaDevices.getUserMedia({
          video: true,
          audio: false,
        });

        if (!active) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        streamRef.current = stream;

        const video = videoRef.current;
        if (!video) throw new Error("Video element not available.");

        video.srcObject = stream;
        await video.play();

        if (!active) return;

        setCameraReady(true);
        setStatus("Face detection is running.");

        const detect = () => {
          if (!active || !videoRef.current) return;

          const now = performance.now();

          if (
            videoRef.current.readyState >= 2 &&
            now > lastTimestampRef.current
          ) {
            lastTimestampRef.current = now;

            const result = detectFacePosition(
              videoRef.current,
              now
            );

            setMessage(result.message);
          }

          animationRef.current = requestAnimationFrame(detect);
        };

        animationRef.current = requestAnimationFrame(detect);
      } catch (error) {
        console.error("Face detection test failed:", error);

        if (active) {
          setStatus("Test failed.");
          setMessage(
            error instanceof Error
              ? error.message
              : "An unexpected error occurred."
          );
        }
      }
    };

    void startTest();

    return () => {
      active = false;

      if (animationRef.current !== null) {
        cancelAnimationFrame(animationRef.current);
      }

      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;

      if (videoRef.current) {
        videoRef.current.srcObject = null;
      }

      closeFaceLandmarker();
    };
  }, []);

  return (
    <main className="min-h-screen bg-[#080d1a] text-white flex flex-col items-center justify-center p-6">
      <h1 className="text-2xl font-bold mb-3">
        SmartHire AI — Face Detection Test
      </h1>

      <p className="text-gray-400 mb-6">{status}</p>

      <video
        ref={videoRef}
        autoPlay
        muted
        playsInline
        className="w-full max-w-xl rounded-2xl border border-white/20 bg-black"
      />

      <div className="mt-6 rounded-xl bg-[#10182a] border border-white/10 p-5 w-full max-w-xl text-center">
        <p className="text-lg font-semibold">
          {message}
        </p>

        {cameraReady && (
          <p className="text-sm text-gray-400 mt-2">
            Camera is active. This is an approximate head-position cue,
            not an eye-gaze measurement.
          </p>
        )}
      </div>
    </main>
  );
}

export default FaceLandmarkTest;
