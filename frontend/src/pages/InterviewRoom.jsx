import { useCallback, useEffect, useRef, useState } from "react";
import api, { errorMessage } from "../api";
import { Chip, cap, fmtDur } from "../components/ui";

const pick = (list) => list.find((m) => window.MediaRecorder?.isTypeSupported?.(m)) || "";
const extOf = (mime) => (mime.includes("mp4") ? "mp4" : mime.includes("ogg") ? "ogg" : "webm");
const stopRecorder = (r) =>
  new Promise((res) => {
    if (!r || r.state === "inactive") return res();
    r.onstop = res;
    r.stop();
  });

const deviceError = (e) =>
  e.name === "NotAllowedError" ? "Camera/microphone permission was blocked. Allow access in the browser address bar and try again."
  : e.name === "NotFoundError" ? "No camera or microphone was found on this device."
  : e.name === "NotReadableError" ? "Your camera or microphone is being used by another app. Close it and try again."
  : "Could not access the camera and microphone.";

export default function InterviewRoom({ session, onFinished }) {
  const questions = session.questions;
  const [phase, setPhase] = useState("lobby"); // lobby | live | uploading
  const [stream, setStream] = useState(null);
  const [level, setLevel] = useState(0);
  const [error, setError] = useState("");
  const [idx, setIdx] = useState(0);
  const [left, setLeft] = useState(null);
  const [progress, setProgress] = useState(0);
  const [uploadFailed, setUploadFailed] = useState(false);

  const videoRef = useRef();
  const rec = useRef({ video: null, audio: null });
  const chunks = useRef({ video: [], audio: [] });
  const mimes = useRef({ video: "", audio: "" });
  const qStart = useRef(0);
  const advancing = useRef(false);
  const streamRef = useRef(null);

  // show the camera preview
  useEffect(() => {
    if (videoRef.current) videoRef.current.srcObject = stream;
  }, [stream, phase]);

  // microphone level meter
  useEffect(() => {
    if (!stream || !stream.getAudioTracks().length) return;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    const ctx = new Ctx();
    const an = ctx.createAnalyser();
    an.fftSize = 256;
    ctx.createMediaStreamSource(stream).connect(an);
    const buf = new Uint8Array(an.fftSize);
    const t = setInterval(() => {
      an.getByteTimeDomainData(buf);
      let peak = 0;
      for (const v of buf) peak = Math.max(peak, Math.abs(v - 128));
      setLevel(Math.min(100, peak * 1.6));
    }, 100);
    return () => { clearInterval(t); ctx.close().catch(() => {}); };
  }, [stream]);

  // stop devices when leaving the page
  useEffect(() => () => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    Object.values(rec.current).forEach((r) => r && r.state !== "inactive" && r.stop());
  }, []);

  // warn before closing the tab mid-interview
  useEffect(() => {
    if (phase === "lobby") return;
    const h = (e) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [phase]);

  const enableDevices = async () => {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      return setError("This browser can't record video. Use the latest Chrome, Edge or Firefox.");
    }
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { width: 1280, height: 720 }, audio: true });
      streamRef.current = s;
      setStream(s);
    } catch (e) { setError(deviceError(e)); }
  };

  const startRecorders = () => {
    chunks.current = { video: [], audio: [] };
    const vm = pick(["video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm", "video/mp4"]);
    const am = pick(["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"]);
    const make = (kind, src, mime) => {
      const r = new MediaRecorder(src, mime ? { mimeType: mime } : undefined);
      mimes.current[kind] = r.mimeType || mime || "";
      r.ondataavailable = (e) => e.data.size && chunks.current[kind].push(e.data);
      r.start(1000);
      rec.current[kind] = r;
    };
    make("video", streamRef.current, vm);
    try { make("audio", new MediaStream(streamRef.current.getAudioTracks()), am); } catch { /* audio file is optional */ }
  };

  const begin = async () => {
    setError("");
    try {
      await api.post(`/api/interviews/${session.id}/start`);
      startRecorders();
      setIdx(0);
      setPhase("live");
    } catch (e) { setError(errorMessage(e)); }
  };

  // per-question countdown
  useEffect(() => {
    if (phase !== "live") return;
    qStart.current = Date.now();
    setLeft(questions[idx].time_limit_seconds);
    const t = setInterval(() => setLeft((l) => (l === null ? l : l - 1)), 1000);
    return () => clearInterval(t);
  }, [phase, idx]);

  const upload = useCallback(async (skip = false) => {
    setPhase("uploading"); setUploadFailed(false); setError("");
    try {
      if (!skip) {
        const form = new FormData();
        for (const kind of ["video", "audio"]) {
          if (!chunks.current[kind].length) continue;
          const type = mimes.current[kind] || (kind === "video" ? "video/webm" : "audio/webm");
          form.append(kind, new File(chunks.current[kind], `${kind}.${extOf(type)}`, { type }));
        }
        if ([...form.keys()].length) {
          await api.post(`/api/interviews/${session.id}/recordings`, form, {
            onUploadProgress: (e) => e.total && setProgress(Math.round((e.loaded / e.total) * 100)),
          });
        }
      }
      const { data } = await api.post(`/api/interviews/${session.id}/complete`);
      onFinished(data);
    } catch (e) {
      setError(errorMessage(e)); setUploadFailed(true);
    }
  }, [session.id, onFinished]);

  const finish = async () => {
    setPhase("uploading");
    await Promise.all([stopRecorder(rec.current.video), stopRecorder(rec.current.audio)]);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    upload();
  };

  const next = async () => {
    if (advancing.current) return;
    advancing.current = true;
    const q = questions[idx];
    const seconds = Math.max(0, Math.round((Date.now() - qStart.current) / 1000));
    try { await api.put(`/api/interviews/${session.id}/questions/${q.id}/answer`, { duration_seconds: seconds }); }
    catch { /* a failed save shouldn't stop the interview */ }
    if (idx + 1 < questions.length) setIdx(idx + 1);
    else await finish();
    advancing.current = false;
  };

  // auto-advance when the timer runs out
  useEffect(() => {
    if (phase === "live" && left !== null && left <= 0) next();
  }, [left]);

  const q = questions[idx];
  const last = idx === questions.length - 1;
  const pct = phase === "live" && left !== null ? Math.max(0, (left / q.time_limit_seconds) * 100) : 0;

  return (
    <div className="grid lg:grid-cols-2 gap-6">
      <div>
        <div className="relative aspect-video overflow-hidden rounded-xl bg-ink">
          {stream ? (
            <video ref={videoRef} autoPlay muted playsInline className="h-full w-full object-cover" style={{ transform: "scaleX(-1)" }} />
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-slate-300">Camera preview appears here</div>
          )}
          {phase === "live" && (
            <span className="absolute left-3 top-3 flex items-center gap-1.5 rounded-full bg-black/60 px-2.5 py-1 text-xs text-white">
              <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" /> REC
            </span>
          )}
        </div>
        {stream && (
          <div className="mt-3">
            <p className="text-xs text-slate-500 mb-1">Microphone level (speak to test)</p>
            <div className="h-2 rounded-full bg-slate-200 overflow-hidden">
              <div className="h-full bg-accent transition-all" style={{ width: `${level}%` }} />
            </div>
          </div>
        )}
      </div>

      <div>
        {phase === "lobby" && (
          <div className="rounded-xl border border-slate-200 bg-white p-6">
            <h1 className="text-xl font-semibold">{session.interview_type === "hr" ? "HR" : cap(session.interview_type)} interview</h1>
            <div className="flex flex-wrap gap-1.5 mt-2">
              <Chip>{cap(session.difficulty)}</Chip><Chip>{cap(session.domain)}</Chip><Chip>{questions.length} questions</Chip>
            </div>
            <ul className="mt-4 text-sm text-slate-600 space-y-1 list-disc ml-5">
              <li>Each question has its own timer and moves on when time is up.</li>
              <li>Your video and audio are recorded and saved to your account.</li>
              <li>Sit in good light and look at the camera while you answer.</li>
            </ul>
            {error && <p className="text-sm text-red-600 mt-4">{error}</p>}
            <div className="mt-5 flex gap-3">
              {!stream ? (
                <button onClick={enableDevices} className="rounded-lg bg-accent text-white px-4 py-2 font-medium hover:bg-accent-dark">
                  Enable camera and microphone
                </button>
              ) : (
                <button onClick={begin} className="rounded-lg bg-accent text-white px-4 py-2 font-medium hover:bg-accent-dark">
                  Start interview
                </button>
              )}
            </div>
          </div>
        )}

        {phase === "live" && (
          <div className="rounded-xl border border-slate-200 bg-white p-6">
            <div className="flex items-center justify-between text-sm text-slate-500">
              <span>Question {idx + 1} of {questions.length}</span>
              <span className={`font-mono text-lg ${left !== null && left <= 10 ? "text-red-600" : "text-ink"}`}>{fmtDur(Math.max(0, left ?? 0))}</span>
            </div>
            <div className="mt-2 h-1.5 rounded-full bg-slate-200 overflow-hidden">
              <div className="h-full bg-accent transition-all duration-1000 ease-linear" style={{ width: `${pct}%` }} />
            </div>
            <div className="mt-5"><Chip>{q.category}</Chip></div>
            <p className="mt-3 text-xl leading-snug">{q.text}</p>
            <button onClick={next} disabled={advancing.current}
              className="mt-6 rounded-lg bg-accent text-white px-4 py-2 font-medium hover:bg-accent-dark disabled:opacity-60">
              {last ? "Finish interview" : "Next question"}
            </button>
          </div>
        )}

        {phase === "uploading" && (
          <div className="rounded-xl border border-slate-200 bg-white p-6">
            <h2 className="font-semibold">{uploadFailed ? "Upload problem" : "Saving your interview…"}</h2>
            {!uploadFailed && (
              <div className="mt-3 h-2 rounded-full bg-slate-200 overflow-hidden">
                <div className="h-full bg-accent transition-all" style={{ width: `${progress}%` }} />
              </div>
            )}
            {error && <p className="text-sm text-red-600 mt-3">{error}</p>}
            {uploadFailed && (
              <div className="mt-4 flex gap-4 text-sm font-medium">
                <button className="text-accent" onClick={() => upload()}>Retry upload</button>
                <button className="text-slate-600" onClick={() => upload(true)}>Finish without recording</button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
