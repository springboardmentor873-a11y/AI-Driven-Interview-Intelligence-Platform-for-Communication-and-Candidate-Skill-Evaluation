import { useEffect, useRef, useState } from "react";
import {
  Camera,
  CheckCircle2,
  Eye,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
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
  const [sessionNonce, setSessionNonce] = useState(0);

  useEffect(() => {
    let active = true;

    const startTest = async () => {
      try {
        setCameraReady(false);
        setStatus("Loading face detection model...");
        setMessage("Preparing landmark engine...");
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
          setCameraReady(false);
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
  }, [sessionNonce]);

  const handleRestartCamera = () => {
    if (animationRef.current !== null) {
      cancelAnimationFrame(animationRef.current);
      animationRef.current = null;
    }
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    closeFaceLandmarker();
    lastTimestampRef.current = -1;
    setSessionNonce((prev) => prev + 1);
  };

  return (
    <div className="min-h-screen bg-[#eef2f6] text-slate-800 flex flex-col">
      {/* Top JKBOSE-style Latest Update Ticker */}
      <div className="flex items-center border-b border-amber-500 bg-[#f4b400] text-slate-900">
        <div className="shrink-0 bg-[#083b68] px-4 py-2 text-[11px] font-bold uppercase tracking-wider text-white">
          Latest Update
        </div>
        <div className="flex items-center gap-2 overflow-x-auto whitespace-nowrap px-4 py-1.5 text-xs font-semibold">
          <span className="rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
            Live
          </span>
          <span>
            SmartHire AI Proctoring Diagnostic — Real-time camera &amp; face
            landmark calibration test.
          </span>
        </div>
      </div>

      {/* Top Portal Header */}
      <header className="border-b border-slate-200 bg-[#0b4f8a] text-white shadow-sm">
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded bg-[#f4b400] text-slate-950 shadow-sm">
              <Eye size={22} />
            </div>
            <div>
              <p className="text-base font-bold leading-tight">
                SmartHire AI — Face Detection Test
              </p>
              <p className="text-[11px] font-semibold tracking-wider text-amber-300">
                CAMERA &amp; LANDMARK VERIFICATION PORTAL
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleRestartCamera}
            className="inline-flex items-center gap-1.5 rounded bg-white px-3 py-1.5 text-xs font-bold text-[#0b4f8a] shadow-sm transition hover:bg-amber-50"
          >
            <RefreshCw size={14} />
            Restart Test
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col items-center justify-center px-4 py-8 space-y-6">
        {/* Status Banner Card */}
        <section className="w-full overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-2.5 text-white">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
              <Camera size={15} className="text-[#f4b400]" />
              <span>Diagnostic Status</span>
            </div>

            <span
              className={`rounded px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                cameraReady
                  ? "bg-emerald-400 text-slate-950"
                  : "bg-[#f4b400] text-slate-950"
              }`}
            >
              {cameraReady ? "CAMERA ACTIVE" : "STANDBY"}
            </span>
          </div>

          <div className="flex flex-col justify-between gap-2 border-l-4 border-l-[#f4b400] px-5 py-3.5 sm:flex-row sm:items-center">
            <p className="text-sm font-bold text-[#0b4f8a]">{status}</p>
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600">
              {cameraReady ? (
                <>
                  <CheckCircle2 size={14} className="text-emerald-600" />
                  Stream connected
                </>
              ) : (
                <>
                  <Sparkles size={14} className="text-amber-600" />
                  Awaiting feed
                </>
              )}
            </span>
          </div>
        </section>

        {/* Live Camera Feed Card */}
        <section className="w-full overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-2.5 text-white">
            <span className="text-xs font-bold uppercase tracking-wider">
              Live Camera Feed
            </span>
            <span className="text-[11px] font-medium text-blue-100">
              Local Browser Processing
            </span>
          </div>

          <div className="bg-slate-900 p-4 sm:p-5">
            <video
              ref={videoRef}
              autoPlay
              muted
              playsInline
              className="mx-auto aspect-video w-full max-w-xl rounded border-2 border-[#f4b400]/70 bg-black object-cover"
            />
          </div>
        </section>

        {/* Detection Output & Notice Card */}
        <section className="w-full overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-2.5 text-white">
            <span className="text-xs font-bold uppercase tracking-wider">
              Face Position Readout
            </span>
            <span className="rounded bg-[#f4b400] px-2 py-0.5 text-[10px] font-bold text-slate-950">
              LIVE CUE
            </span>
          </div>

          <div className="border-l-4 border-l-[#0b4f8a] p-5 text-center">
            <p className="text-lg font-bold text-[#0b4f8a]">{message}</p>

            {cameraReady && (
              <div className="mt-4 flex items-start justify-center gap-2 rounded border border-amber-200 bg-amber-50/80 p-3 text-left text-xs text-amber-950">
                <ShieldAlert
                  size={16}
                  className="mt-0.5 shrink-0 text-amber-700"
                />
                <span>
                  Camera is active. This is an approximate head-position cue,
                  not an eye-gaze measurement.
                </span>
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

export default FaceLandmarkTest;
