from pathlib import Path

web_routes_path = Path("app/web_routes.py")
content = web_routes_path.read_text(encoding="utf-8")

start_marker = 'LIVE_INTERVIEW_SCRIPT = r"""'
end_marker = '\n\n# Script for Practice Library Page'

start_pos = content.find(start_marker)
if start_pos == -1:
    start_marker = 'LIVE_INTERVIEW_SCRIPT = """'
    start_pos = content.find(start_marker)

end_pos = content.find(end_marker, start_pos)

if start_pos == -1 or end_pos == -1:
    print(f"ERROR: Markers not found! start={start_pos}, end={end_pos}")
    exit(1)

new_script = r'''LIVE_INTERVIEW_SCRIPT = r"""
<script>
document.addEventListener("DOMContentLoaded", async () => {
  let token = localStorage.getItem("smarthire_token");

  // Create Modal Overlay for Setup, Preview, Confirmation, and Auth Prompt
  // Ensure it is strictly hidden (display: none) by default with NO full-page blur
  let modalOverlay = document.getElementById("interview-flow-modal");
  if (!modalOverlay) {
    modalOverlay = document.createElement("div");
    modalOverlay.id = "interview-flow-modal";
    modalOverlay.className = "fixed inset-0 z-50 bg-slate-900/40 items-center justify-center p-4 overflow-y-auto";
    modalOverlay.style.display = "none";
    document.body.appendChild(modalOverlay);
  } else {
    modalOverlay.className = "fixed inset-0 z-50 bg-slate-900/40 items-center justify-center p-4 overflow-y-auto";
    modalOverlay.style.display = "none";
  }

  // Always initialize the interview room UI so candidate controls, timer, mic, and question card are interactive
  initializeInterviewRoom();

  function showAuthPromptModal(onSuccessCallback = null) {
    modalOverlay.style.display = "flex";
    modalOverlay.innerHTML = `
      <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 md:p-8 flex flex-col gap-5 border border-slate-200 text-slate-900 text-center relative animate-in fade-in zoom-in-95 duration-150">
        <button id="close-auth-modal-btn" class="absolute top-4 right-4 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors" title="Close">
          <span class="material-symbols-outlined text-[20px]">close</span>
        </button>
        <div class="w-14 h-14 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center mx-auto border border-blue-100">
          <span class="material-symbols-outlined text-[32px]">lock</span>
        </div>
        <div>
          <h2 class="text-[20px] font-bold text-slate-900">Candidate Login Required</h2>
          <p class="text-[13.5px] text-slate-500 mt-1.5 leading-relaxed">
            Please log in to your SmartHire candidate profile to generate personalized AI interview questions and save your assessment.
          </p>
        </div>
        <div class="flex flex-col gap-2.5 pt-2">
          <button id="quick-demo-login-btn" class="w-full py-3 px-5 rounded-xl bg-blue-600 text-white font-semibold text-[14px] shadow-sm hover:bg-blue-700 active:scale-[0.99] transition-all flex items-center justify-center gap-2">
            <span class="material-symbols-outlined text-[18px]">bolt</span>
            <span>Instant Demo Candidate Access (1-Click)</span>
          </button>
          <button id="go-to-login-btn" class="w-full py-2.5 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-[13px] font-medium transition-colors">
            Go to Candidate Login Page
          </button>
        </div>
      </div>
    `;

    document.getElementById("close-auth-modal-btn").onclick = () => {
      modalOverlay.style.display = "none";
    };

    document.getElementById("quick-demo-login-btn").onclick = async () => {
      const btn = document.getElementById("quick-demo-login-btn");
      btn.disabled = true;
      btn.innerHTML = `<span class="material-symbols-outlined text-[18px] animate-spin">sync</span><span>Signing in as Demo Candidate...</span>`;
      try {
        const resp = await fetch("/api/v1/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: "candidate@smarthire.ai", password: "CandidatePass123!" })
        });
        if (resp.ok) {
          const authData = await resp.json();
          localStorage.setItem("smarthire_token", authData.access_token);
          localStorage.setItem("smarthire_user", JSON.stringify(authData.user));
          token = authData.access_token;
          modalOverlay.style.display = "none";
          if (onSuccessCallback) {
            onSuccessCallback();
          } else {
            initializeInterviewRoom();
          }
        } else {
          window.location.href = "/login";
        }
      } catch(e) {
        window.location.href = "/login";
      }
    };

    document.getElementById("go-to-login-btn").onclick = () => {
      window.location.href = "/login";
    };
  }

  async function initializeInterviewRoom() {
    const urlParams = new URLSearchParams(window.location.search);
    let sessionId = urlParams.get("interview_id") || urlParams.get("session_id") || localStorage.getItem("smarthire_active_session_id");
    let targetResumeId = urlParams.get("resume_id");

    let questions = [];
    let submittedAnswers = [];
    let currentQuestionIdx = 0;
    let reviewingQuestionIdx = null;
    let speechStartTime = Date.now();
    let currentTranscript = "";
    let activeInterviewMeta = null;

    // Countdown Timer State
    let timerInterval = null;
    let remainingSeconds = 30 * 60;
    let totalDurationSeconds = 30 * 60;
    let isTimerPaused = false;

    // Speech Recognition Object
    let recognition = null;
    let isMicActive = true;

    // Camera Preview State
    let isCamActive = true;

    // Query room elements
    const transcriptFeed = document.getElementById("transcript-feed");
    const timerDisplay = document.getElementById("session-timer");
    const pauseBtn = document.getElementById("pause-btn");
    const skipBtn = document.getElementById("skip-btn");
    const finishBtn = document.getElementById("finish-btn");
    const micBtn = document.getElementById("toggle-mic");
    const camBtn = document.getElementById("toggle-cam");
    const micStatusLabel = document.getElementById("mic-status-label");
    const answerInput = document.getElementById("candidate-answer-input");
    const clearBtn = document.getElementById("clear-answer-btn");
    const questionCard = document.getElementById("interview-active-question-card");

    // Submit Response Button (bottom bar)
    const submitBtn = document.getElementById("submit-response-btn") ||
      Array.from(document.querySelectorAll("button")).find(b => (b.textContent || '').includes("Submit"));

    // Ensure candidate typing input & clear button are interactive
    if (answerInput) {
      answerInput.oninput = () => {
        updateWordCountDisplay(answerInput.value);
      };
    }

    if (clearBtn) {
      clearBtn.onclick = () => {
        if (answerInput) {
          answerInput.value = "";
          currentTranscript = "";
          updateWordCountDisplay("");
        }
      };
    }

    // Previous Question Button in Bottom Control Bar
    const submitContainer = submitBtn?.parentNode;
    if (submitContainer && !document.getElementById("prev-question-btn")) {
      const prevBtn = document.createElement("button");
      prevBtn.id = "prev-question-btn";
      prevBtn.type = "button";
      prevBtn.className = "flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed";
      prevBtn.innerHTML = `
        <span class="material-symbols-outlined text-[16px]">arrow_back</span>
        <span>Previous</span>
      `;
      prevBtn.disabled = true;
      prevBtn.onclick = () => navigateToPreviousQuestion();
      submitContainer.insertBefore(prevBtn, submitContainer.firstChild);
    }

    // Camera toggle button
    if (camBtn) {
      camBtn.onclick = () => {
        isCamActive = !isCamActive;
        const pip = document.querySelector(".aspect-video.rounded-xl") || document.querySelector("div.w-32.aspect-video");
        const camIcon = camBtn.querySelector(".material-symbols-outlined");
        if (isCamActive) {
          camBtn.classList.remove("bg-slate-200", "text-slate-600");
          camBtn.classList.add("bg-card", "text-text");
          if (camIcon) camIcon.innerText = "videocam";
          if (pip) pip.style.display = "block";
        } else {
          camBtn.classList.add("bg-slate-200", "text-slate-600");
          camBtn.classList.remove("bg-card", "text-text");
          if (camIcon) camIcon.innerText = "videocam_off";
          if (pip) pip.style.display = "none";
        }
      };
    }

    // Pause timer button
    if (pauseBtn) {
      pauseBtn.onclick = () => {
        isTimerPaused = !isTimerPaused;
        const pauseIcon = pauseBtn.querySelector(".material-symbols-outlined");
        const pauseLabel = pauseBtn.querySelector("span:not(.material-symbols-outlined)");
        if (isTimerPaused) {
          pauseBtn.classList.add("bg-amber-100", "text-amber-800", "border-amber-200");
          if (pauseIcon) pauseIcon.innerText = "play_arrow";
          if (pauseLabel) pauseLabel.innerText = "Resume";
        } else {
          pauseBtn.classList.remove("bg-amber-100", "text-amber-800", "border-amber-200");
          if (pauseIcon) pauseIcon.innerText = "pause";
          if (pauseLabel) pauseLabel.innerText = "Pause";
        }
      };
    }

    // Skip question button
    if (skipBtn) {
      skipBtn.onclick = () => {
        if (!questions || questions.length === 0) return;
        if (confirm("Skip this question and move to the next topic?")) {
          currentQuestionIdx = Math.min(questions.length - 1, currentQuestionIdx + 1);
          reviewingQuestionIdx = null;
          renderCurrentQuestion();
        }
      };
    }

    // Finish / End session button
    if (finishBtn) {
      finishBtn.onclick = () => {
        if (!sessionId || questions.length === 0) {
          showConfigurationModal();
          return;
        }
        showFinishConfirmationModal();
      };
    }

    // Check for Active Session to Resume / Recover from Browser Refresh
    if (sessionId) {
      await checkAndResumeSession(sessionId);
    } else {
      await showUnstartedInterviewState();
    }

    function updateWordCountDisplay(text) {
      const words = (text || "").trim().split(/\s+/).filter(Boolean);
      const countEl = document.getElementById("answer-word-count");
      const timeEl = document.getElementById("answer-est-time");
      if (countEl) countEl.innerText = `${words.length} words`;
      if (timeEl) {
        const estSecs = Math.round((words.length / 130) * 60);
        timeEl.innerText = `~${estSecs}s spoken pace`;
      }
    }

    // -------------------------------------------------------------
    // Unstarted State: Live Interactive Setup Stage in Card
    // -------------------------------------------------------------
    async function showUnstartedInterviewState() {
      modalOverlay.style.display = "none";

      let candidateResumes = [];
      if (token) {
        try {
          const res = await fetch("/api/v1/resumes/my-resumes", {
            headers: { "Authorization": `Bearer ${token}` }
          });
          if (res.ok) candidateResumes = await res.json();
        } catch(e){}
      }

      const primaryResume = candidateResumes.find(r => r.is_primary) || candidateResumes[0];
      const defaultRole = urlParams.get("role") || primaryResume?.detected_role || "Full Stack Engineer";
      const defaultSkills = urlParams.get("skills") || (primaryResume?.extracted_skills?.all_skills || ["Python", "FastAPI", "React", "PostgreSQL", "Docker"]).slice(0, 8).join(", ");
      const defaultType = urlParams.get("type") || "mixed";
      const defaultDifficulty = urlParams.get("difficulty") || "Medium";
      const defaultCount = urlParams.get("count") || "5";
      const defaultDuration = urlParams.get("duration") || "30";

      const qBadge = document.getElementById("interview-question-badge");
      const tBadge = document.getElementById("interview-topic-badge");
      const dBadge = document.getElementById("interview-difficulty-badge");
      const progLabel = document.getElementById("interview-progress-label");
      const progPercent = document.getElementById("interview-progress-percent");
      const progFill = document.getElementById("interview-progress-bar-fill");
      const qText = document.getElementById("interview-question-text");

      if (qBadge) qBadge.innerText = "Setup & Configuration";
      if (tBadge) tBadge.innerText = "Role & Skills Calibration";
      if (dBadge) dBadge.innerText = "Status: Not Started";
      if (progLabel) progLabel.innerText = "Ready to Begin";
      if (progPercent) progPercent.innerText = "0% Completed";
      if (progFill) progFill.style.width = "0%";

      if (qText) {
        qText.innerHTML = `
          <div class="space-y-4 pt-1 text-left">
            <div>
              <h3 class="text-base font-bold text-text leading-snug">
                Configure your AI Mock Interview
              </h3>
              <p class="text-xs text-muted mt-0.5 leading-relaxed">
                Select your target role, difficulty, and question count below. Click <strong>Start Interview</strong> to generate questions and begin practicing immediately.
              </p>
            </div>

            <div id="stage-error-banner" class="hidden p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium flex items-center justify-between gap-2">
              <span id="stage-error-text">Please enter a valid job role.</span>
              <button type="button" id="stage-retry-btn" class="hidden px-2.5 py-1 rounded bg-red-600 text-white text-[11px] font-semibold hover:bg-red-700">Retry</button>
            </div>

            <div id="stage-status-banner" class="hidden p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary text-xs font-semibold flex items-center gap-2">
              <span class="material-symbols-outlined text-[18px] animate-spin">sync</span>
              <span id="stage-status-text">Synthesizing personalized AI questions...</span>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label for="stage-role" class="block text-xs font-bold text-text mb-1">Target Job Role <span class="text-red-500">*</span></label>
                <input type="text" id="stage-role" value="${defaultRole}" placeholder="e.g. Full Stack Engineer"
                  class="w-full px-3 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all" />
              </div>
              <div>
                <label for="stage-skills" class="block text-xs font-bold text-text mb-1">Target Skills <span class="text-muted font-normal text-[11px]">(comma-separated)</span></label>
                <input type="text" id="stage-skills" value="${defaultSkills}" placeholder="Python, FastAPI, React, PostgreSQL"
                  class="w-full px-3 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all" />
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label for="stage-type" class="block text-xs font-bold text-text mb-1">Interview Track <span class="text-red-500">*</span></label>
                <select id="stage-type" class="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all">
                  <option value="mixed" ${defaultType === 'mixed' ? 'selected' : ''}>Mixed (Tech + Behavioral)</option>
                  <option value="technical" ${defaultType === 'technical' ? 'selected' : ''}>Technical Interview</option>
                  <option value="behavioral" ${defaultType === 'behavioral' ? 'selected' : ''}>Behavioral (STAR Method)</option>
                  <option value="skill_based" ${defaultType === 'skill_based' ? 'selected' : ''}>Skill-Based Deep Dive</option>
                  <option value="hr" ${defaultType === 'hr' ? 'selected' : ''}>HR & Situational</option>
                </select>
              </div>
              <div>
                <label for="stage-diff" class="block text-xs font-bold text-text mb-1">Difficulty Level <span class="text-red-500">*</span></label>
                <select id="stage-diff" class="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all">
                  <option value="Entry" ${defaultDifficulty === 'Entry' ? 'selected' : ''}>Entry Level</option>
                  <option value="Medium" ${defaultDifficulty === 'Medium' ? 'selected' : ''}>Mid-Level</option>
                  <option value="Senior" ${defaultDifficulty === 'Senior' ? 'selected' : ''}>Senior Engineer</option>
                  <option value="Lead" ${defaultDifficulty === 'Lead' ? 'selected' : ''}>Lead / Principal</option>
                </select>
              </div>
              <div>
                <label for="stage-count" class="block text-xs font-bold text-text mb-1">Number of Questions <span class="text-red-500">*</span></label>
                <select id="stage-count" class="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all">
                  <option value="3" ${defaultCount === '3' ? 'selected' : ''}>3 Questions (~10m)</option>
                  <option value="5" ${defaultCount === '5' ? 'selected' : ''}>5 Questions (~20m)</option>
                  <option value="8" ${defaultCount === '8' ? 'selected' : ''}>8 Questions (~35m)</option>
                  <option value="10" ${defaultCount === '10' ? 'selected' : ''}>10 Questions (~45m)</option>
                </select>
              </div>
            </div>

            <div class="pt-2 flex flex-wrap items-center gap-3">
              <button type="button" id="stage-start-btn" class="px-6 py-3 rounded-xl bg-primary text-white text-xs font-bold shadow-xs hover:bg-primary-hover active:scale-[0.99] transition-all flex items-center gap-2">
                <span class="material-symbols-outlined text-[18px]">play_arrow</span>
                <span id="stage-start-btn-label">Start Interview</span>
              </button>
              <button type="button" id="stage-modal-btn" class="px-4 py-2.5 rounded-xl bg-slate-100 text-slate-700 hover:bg-slate-200 text-xs font-semibold transition-colors flex items-center gap-1.5">
                <span class="material-symbols-outlined text-[16px]">tune</span>
                <span>Advanced Modal</span>
              </button>
              <span class="text-xs text-muted flex items-center gap-1">
                <span class="material-symbols-outlined text-[16px] text-emerald-600">verified</span>
                <span>Includes speech recognition & STAR evaluation</span>
              </span>
            </div>
          </div>
        `;

        const stageStartBtn = document.getElementById("stage-start-btn");
        if (stageStartBtn) stageStartBtn.onclick = () => triggerGenerateInterviewFromCard();
        const stageModalBtn = document.getElementById("stage-modal-btn");
        if (stageModalBtn) stageModalBtn.onclick = () => showConfigurationModal();
      }

      if (submitBtn) {
        submitBtn.innerHTML = `
          <span>Start Interview</span>
          <span class="material-symbols-outlined text-[16px]">play_arrow</span>
        `;
        submitBtn.disabled = false;
        submitBtn.onclick = () => triggerGenerateInterviewFromCard();
      }

      initializeSpeechRecognition(false);
    }

    async function triggerGenerateInterviewFromCard() {
      if (!token) {
        showAuthPromptModal(() => triggerGenerateInterviewFromCard());
        return;
      }

      const roleInput = document.getElementById("stage-role") || document.getElementById("cfg-role");
      const skillsInput = document.getElementById("stage-skills") || document.getElementById("cfg-skills");
      const typeSelect = document.getElementById("stage-type") || document.getElementById("cfg-type");
      const diffSelect = document.getElementById("stage-diff") || document.getElementById("cfg-difficulty");
      const countSelect = document.getElementById("stage-count") || document.getElementById("cfg-count");

      const role = (roleInput ? roleInput.value : "").trim() || "Full Stack Engineer";
      const skillsStr = (skillsInput ? skillsInput.value : "").trim();
      const skills = skillsStr ? skillsStr.split(",").map(s => s.trim()).filter(Boolean) : ["Python", "FastAPI"];
      const type = (typeSelect ? typeSelect.value : "") || "mixed";
      const difficulty = (diffSelect ? diffSelect.value : "") || "Medium";
      const count = parseInt(countSelect ? countSelect.value : "5", 10) || 5;

      const statusBanner = document.getElementById("stage-status-banner");
      const statusText = document.getElementById("stage-status-text");
      const errorBanner = document.getElementById("stage-error-banner");
      const errorText = document.getElementById("stage-error-text");
      const retryBtn = document.getElementById("stage-retry-btn");
      const startBtn = document.getElementById("stage-start-btn");

      if (errorBanner) errorBanner.classList.add("hidden");
      if (statusBanner) statusBanner.classList.remove("hidden");
      if (statusText) statusText.innerText = "Analyzing candidate profile & synthesizing AI questions...";
      if (startBtn) {
        startBtn.disabled = true;
        startBtn.innerHTML = `<span class="material-symbols-outlined text-[18px] animate-spin">sync</span><span>Starting Interview...</span>`;
      }
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<span class="material-symbols-outlined text-[16px] animate-spin">sync</span><span>Generating Questions...</span>`;
      }

      try {
        const resp = await fetch("/api/v1/interviews/generate", {
          method: "POST",
          headers: {
            "Authorization": `Bearer ${token}`,
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            job_role: role,
            required_skills: skills,
            interview_type: type,
            difficulty: difficulty,
            number_of_questions: count,
            duration_minutes: 30,
            resume_id: targetResumeId || null,
          }),
        });

        if (!resp.ok) {
          const errData = await resp.json().catch(() => ({}));
          const errMsg = errData.detail || `Server error (${resp.status})`;
          if (statusBanner) statusBanner.classList.add("hidden");
          if (errorBanner) {
            errorBanner.classList.remove("hidden");
            if (errorText) errorText.innerText = "Generation error: " + errMsg;
            if (retryBtn) {
              retryBtn.classList.remove("hidden");
              retryBtn.onclick = () => triggerGenerateInterviewFromCard();
            }
          }
          if (startBtn) {
            startBtn.disabled = false;
            startBtn.innerHTML = `<span class="material-symbols-outlined text-[18px]">play_arrow</span><span>Start Interview</span>`;
          }
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `<span>Start Interview</span><span class="material-symbols-outlined text-[16px]">play_arrow</span>`;
          }
          return;
        }

        const sessionData = await resp.json();
        sessionId = sessionData.session_id;

        try {
          await fetch(`/api/v1/interviews/sessions/${sessionId}/start`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${token}` }
          });
        } catch(startErr) {
          console.warn("Session start timestamp notice:", startErr);
        }

        localStorage.setItem("smarthire_active_session_id", sessionId);
        window.history.replaceState({}, "", `/live-mock-interview?session_id=${sessionId}`);

        activeInterviewMeta = sessionData;
        questions = sessionData.questions || [];
        submittedAnswers = [];
        currentQuestionIdx = 0;
        reviewingQuestionIdx = null;

        totalDurationSeconds = (sessionData.duration_minutes || 30) * 60;
        remainingSeconds = totalDurationSeconds;

        modalOverlay.style.display = "none";

        startCountdownTimer();
        initializeSpeechRecognition(true);
        renderCurrentQuestion();

      } catch(netErr) {
        if (statusBanner) statusBanner.classList.add("hidden");
        if (errorBanner) {
          errorBanner.classList.remove("hidden");
          if (errorText) errorText.innerText = "Network connection error: " + netErr.message;
          if (retryBtn) {
            retryBtn.classList.remove("hidden");
            retryBtn.onclick = () => triggerGenerateInterviewFromCard();
          }
        }
        if (startBtn) {
          startBtn.disabled = false;
          startBtn.innerHTML = `<span class="material-symbols-outlined text-[18px]">play_arrow</span><span>Start Interview</span>`;
        }
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = `<span>Start Interview</span><span class="material-symbols-outlined text-[16px]">play_arrow</span>`;
        }
      }
    }

    // -------------------------------------------------------------
    // Session Recovery & Refresh Handling
    // -------------------------------------------------------------
    async function checkAndResumeSession(id) {
      try {
        const resp = await fetch(`/api/v1/interviews/sessions/${id}`, {
          headers: { "Authorization": `Bearer ${token}` }
        });

        if (resp.ok) {
          const sessionState = await resp.json();
          if (sessionState.status === "completed" || sessionState.status === "cancelled") {
            const hasExplicitId = urlParams.get("session_id") || urlParams.get("interview_id");
            if (!hasExplicitId || sessionState.status === "cancelled") {
              localStorage.removeItem("smarthire_active_session_id");
              await showUnstartedInterviewState();
              return;
            }
            window.location.href = `/candidate-assessment-report?session_id=${id}`;
            return;
          }

          activeInterviewMeta = sessionState;
          questions = sessionState.questions || [];
          if (questions.length === 0) {
            localStorage.removeItem("smarthire_active_session_id");
            await showUnstartedInterviewState();
            return;
          }

          submittedAnswers = sessionState.submitted_answers || [];
          currentQuestionIdx = Math.min(submittedAnswers.length, Math.max(0, questions.length - 1));

          totalDurationSeconds = (sessionState.duration_minutes || 30) * 60;
          const createdMs = new Date(sessionState.created_at || sessionState.started_at || Date.now()).getTime();
          const elapsedSecs = Math.max(0, Math.round((Date.now() - createdMs) / 1000));
          if (elapsedSecs >= totalDurationSeconds) {
            remainingSeconds = totalDurationSeconds;
          } else {
            remainingSeconds = Math.max(60, totalDurationSeconds - elapsedSecs);
          }

          localStorage.setItem("smarthire_active_session_id", id);
          modalOverlay.style.display = "none";

          startCountdownTimer();
          initializeSpeechRecognition(true);
          renderCurrentQuestion();
          return;
        } else {
          localStorage.removeItem("smarthire_active_session_id");
          await showUnstartedInterviewState();
          return;
        }
      } catch(e) {
        console.warn("Session resume notice:", e);
        localStorage.removeItem("smarthire_active_session_id");
        await showUnstartedInterviewState();
        return;
      }
    }

    // -------------------------------------------------------------
    // Interview Configuration Modal & Starting Workflow
    // -------------------------------------------------------------
    async function showConfigurationModal() {
      if (!token) {
        showAuthPromptModal(() => showConfigurationModal());
        return;
      }

      let candidateResumes = [];
      try {
        const res = await fetch("/api/v1/resumes/my-resumes", {
          headers: { "Authorization": `Bearer ${token}` }
        });
        if (res.ok) candidateResumes = await res.json();
      } catch(e){}

      const primaryResume = candidateResumes.find(r => r.is_primary) || candidateResumes[0];
      const defaultRole = urlParams.get("role") || primaryResume?.detected_role || "Full Stack Engineer";
      const defaultSkills = urlParams.get("skills") || (primaryResume?.extracted_skills?.all_skills || ["Python", "FastAPI", "React", "PostgreSQL", "Docker"]).slice(0, 8).join(", ");
      const defaultType = urlParams.get("type") || "mixed";
      const defaultDifficulty = urlParams.get("difficulty") || "Medium";
      const defaultCount = urlParams.get("count") || "5";
      const defaultDuration = urlParams.get("duration") || "30";
      const resumePillText = primaryResume ? `Using Resume: ${primaryResume.original_filename} (ATS: ${Math.round(primaryResume.ats_score || 88)}%)` : "General Candidate Profile";

      modalOverlay.style.display = "flex";
      modalOverlay.innerHTML = `
        <div class="bg-white max-w-xl w-full rounded-2xl shadow-xl p-6 md:p-8 flex flex-col gap-5 border border-slate-200 text-slate-900 max-h-[92vh] overflow-y-auto animate-in fade-in zoom-in-95 duration-150">
          <div class="flex items-start justify-between">
            <div class="flex items-center gap-3">
              <div class="w-12 h-12 rounded-xl bg-blue-50 flex items-center justify-center text-primary border border-blue-100 shadow-xs">
                <span class="material-symbols-outlined text-[28px]">psychology</span>
              </div>
              <div>
                <h2 class="text-[20px] font-bold text-slate-900">Configure AI Mock Interview</h2>
                <p class="text-xs text-slate-500">Calibrate questions using your target role, level, & skills</p>
              </div>
            </div>
            <button id="close-modal-btn" class="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors" title="Close">
              <span class="material-symbols-outlined text-[20px]">close</span>
            </button>
          </div>

          <div class="px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-primary text-xs font-semibold flex items-center gap-2">
            <span class="material-symbols-outlined text-[16px]">description</span>
            <span>${resumePillText}</span>
          </div>

          <div id="cfg-error-banner" class="hidden p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium flex items-start gap-2.5">
            <span class="material-symbols-outlined text-[18px] text-red-600 shrink-0 mt-0.5">error</span>
            <div id="cfg-error-content" class="flex-1 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
              <span id="cfg-error-text">Please provide all required configuration fields.</span>
            </div>
          </div>

          <form id="interview-config-form" class="flex flex-col gap-4 text-left" novalidate>
            <div>
              <div class="flex items-center justify-between mb-1">
                <label for="cfg-role" class="text-xs font-bold text-slate-700">Target Job Role <span class="text-red-500">*</span></label>
                <span class="text-[11px] text-slate-400">e.g. Frontend Engineer, Full Stack, DevOps</span>
              </div>
              <input type="text" id="cfg-role" value="${defaultRole}" placeholder="e.g. Full Stack Engineer"
                class="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-sm focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all" />
              <p id="cfg-role-err" class="hidden text-[11px] text-red-600 mt-1 font-medium">Job role is required (at least 2 characters).</p>
            </div>

            <div>
              <div class="flex items-center justify-between mb-1">
                <label for="cfg-skills" class="text-xs font-bold text-slate-700">Relevant / Targeted Skills</label>
                <span class="text-[11px] text-slate-400">Comma-separated</span>
              </div>
              <input type="text" id="cfg-skills" value="${defaultSkills}" placeholder="Python, FastAPI, React, PostgreSQL"
                class="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-sm focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all" />
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label for="cfg-type" class="block text-xs font-bold text-slate-700 mb-1">Interview Type <span class="text-red-500">*</span></label>
                <select id="cfg-type" class="w-full px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all">
                  <option value="mixed" ${defaultType === 'mixed' ? 'selected' : ''}>Mixed (Technical + Behavioral + HR)</option>
                  <option value="technical" ${defaultType === 'technical' ? 'selected' : ''}>Technical Interview</option>
                  <option value="behavioral" ${defaultType === 'behavioral' ? 'selected' : ''}>Behavioral (STAR Method)</option>
                  <option value="skill_based" ${defaultType === 'skill_based' ? 'selected' : ''}>Skill-Based Deep Dive</option>
                  <option value="hr" ${defaultType === 'hr' ? 'selected' : ''}>HR & Situational</option>
                </select>
              </div>
              <div>
                <label for="cfg-difficulty" class="block text-xs font-bold text-slate-700 mb-1">Difficulty Level <span class="text-red-500">*</span></label>
                <select id="cfg-difficulty" class="w-full px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all">
                  <option value="Entry" ${defaultDifficulty === 'Entry' ? 'selected' : ''}>Entry Level</option>
                  <option value="Medium" ${defaultDifficulty === 'Medium' ? 'selected' : ''}>Mid-Level</option>
                  <option value="Senior" ${defaultDifficulty === 'Senior' ? 'selected' : ''}>Senior Engineer</option>
                  <option value="Lead" ${defaultDifficulty === 'Lead' ? 'selected' : ''}>Lead / Principal</option>
                </select>
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label for="cfg-count" class="block text-xs font-bold text-slate-700 mb-1">Number of Questions <span class="text-red-500">*</span></label>
                <select id="cfg-count" class="w-full px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all">
                  <option value="3" ${defaultCount === '3' ? 'selected' : ''}>3 Questions (Quick Drill ~10m)</option>
                  <option value="5" ${defaultCount === '5' ? 'selected' : ''}>5 Questions (Standard ~20m)</option>
                  <option value="8" ${defaultCount === '8' ? 'selected' : ''}>8 Questions (Comprehensive ~35m)</option>
                  <option value="10" ${defaultCount === '10' ? 'selected' : ''}>10 Questions (Full Assessment ~45m)</option>
                </select>
              </div>
              <div>
                <label for="cfg-duration" class="block text-xs font-bold text-slate-700 mb-1">Expected Duration <span class="text-red-500">*</span></label>
                <select id="cfg-duration" class="w-full px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all">
                  <option value="15" ${defaultDuration === '15' ? 'selected' : ''}>15 Minutes</option>
                  <option value="30" ${defaultDuration === '30' ? 'selected' : ''}>30 Minutes</option>
                  <option value="45" ${defaultDuration === '45' ? 'selected' : ''}>45 Minutes</option>
                  <option value="60" ${defaultDuration === '60' ? 'selected' : ''}>60 Minutes</option>
                </select>
              </div>
            </div>

            <div id="cfg-status-message" class="hidden p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary text-xs font-semibold flex items-center gap-2">
              <span class="material-symbols-outlined text-[18px] animate-spin">sync</span>
              <span id="cfg-status-text">Synthesizing personalized AI questions...</span>
            </div>

            <div class="flex items-center gap-3 pt-2">
              <button type="button" id="cfg-cancel-btn" class="flex-1 py-3 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition-colors">
                Cancel
              </button>
              <button type="submit" id="start-interview-btn" class="flex-2 py-3 px-5 rounded-xl bg-primary text-white font-bold text-xs shadow-sm hover:bg-primary-hover active:scale-[0.99] transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed">
                <span class="material-symbols-outlined text-[18px]">play_arrow</span>
                <span id="start-btn-label">Start Interview</span>
              </button>
            </div>
          </form>
        </div>
      `;

      let isStartingInterview = false;

      document.getElementById("close-modal-btn").onclick = () => {
        modalOverlay.style.display = "none";
      };

      const cancelBtn = document.getElementById("cfg-cancel-btn");
      if (cancelBtn) {
        cancelBtn.onclick = () => {
          modalOverlay.style.display = "none";
        };
      }

      const form = document.getElementById("interview-config-form");
      const roleInput = document.getElementById("cfg-role");
      const skillsInput = document.getElementById("cfg-skills");
      const typeSelect = document.getElementById("cfg-type");
      const diffSelect = document.getElementById("cfg-difficulty");
      const countSelect = document.getElementById("cfg-count");
      const durSelect = document.getElementById("cfg-duration");
      const startBtn = document.getElementById("start-interview-btn");
      const statusBox = document.getElementById("cfg-status-message");
      const statusText = document.getElementById("cfg-status-text");
      const errorBanner = document.getElementById("cfg-error-banner");
      const errorText = document.getElementById("cfg-error-text");
      const roleErr = document.getElementById("cfg-role-err");

      function showError(msg) {
        errorBanner.classList.remove("hidden");
        errorText.innerText = msg;
        statusBox.classList.add("hidden");
        startBtn.disabled = false;
        startBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px]">play_arrow</span>
          <span>Start Interview</span>
        `;
        isStartingInterview = false;
      }

      function clearError() {
        errorBanner.classList.add("hidden");
        if (roleErr) roleErr.classList.add("hidden");
        roleInput.classList.remove("border-red-500", "ring-2", "ring-red-100");
      }

      roleInput.addEventListener("input", clearError);

      function displayGenerationFailure(detail) {
        isStartingInterview = false;
        statusBox.classList.add("hidden");
        startBtn.disabled = false;
        startBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px]">play_arrow</span>
          <span>Start Interview</span>
        `;
        errorBanner.classList.remove("hidden");
        errorBanner.innerHTML = `
          <span class="material-symbols-outlined text-[18px] text-red-600 shrink-0 mt-0.5">error</span>
          <div class="flex-1 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
            <div>
              <strong class="font-bold text-red-800">Generation Failed:</strong>
              <span class="text-red-700">${detail}</span>
            </div>
            <button type="button" id="cfg-retry-btn" class="shrink-0 px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white font-semibold text-xs shadow-xs transition-colors flex items-center gap-1">
              <span class="material-symbols-outlined text-[14px]">refresh</span>
              <span>Retry</span>
            </button>
          </div>
        `;
        const retryBtn = document.getElementById("cfg-retry-btn");
        if (retryBtn) {
          retryBtn.onclick = () => {
            errorBanner.classList.add("hidden");
            form.dispatchEvent(new Event("submit", { cancelable: true }));
          };
        }
      }

      form.onsubmit = async (e) => {
        e.preventDefault();
        clearError();

        if (isStartingInterview) return;

        const role = roleInput.value.trim();
        if (!role || role.length < 2) {
          roleInput.classList.add("border-red-500", "ring-2", "ring-red-100");
          if (roleErr) roleErr.classList.remove("hidden");
          showError("Target Job Role is required (must be at least 2 characters).");
          roleInput.focus();
          return;
        }

        const validTypes = ["mixed", "technical", "behavioral", "skill_based", "hr"];
        const type = typeSelect.value;
        if (!validTypes.includes(type)) {
          showError("Please select a valid interview type.");
          typeSelect.focus();
          return;
        }

        const validDiffs = ["Entry", "Medium", "Senior", "Lead"];
        const difficulty = diffSelect.value;
        if (!validDiffs.includes(difficulty)) {
          showError("Please select a valid difficulty level.");
          diffSelect.focus();
          return;
        }

        const count = parseInt(countSelect.value, 10);
        if (isNaN(count) || count < 1 || count > 15) {
          showError("Please select a valid number of questions (between 1 and 15).");
          countSelect.focus();
          return;
        }

        const duration = parseInt(durSelect.value, 10);
        if (isNaN(duration) || duration < 10 || duration > 120) {
          showError("Please select an interview duration (at least 10 minutes).");
          durSelect.focus();
          return;
        }

        const skillsStr = skillsInput.value.trim();
        const skills = skillsStr ? skillsStr.split(",").map(s => s.trim()).filter(Boolean) : [];

        isStartingInterview = true;
        startBtn.disabled = true;
        startBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px] animate-spin">sync</span>
          <span>Starting Interview...</span>
        `;
        statusBox.classList.remove("hidden");
        statusText.innerText = "Analyzing candidate profile & synthesizing AI questions...";

        try {
          const resp = await fetch("/api/v1/interviews/generate", {
            method: "POST",
            headers: {
              "Authorization": `Bearer ${token}`,
              "Content-Type": "application/json"
            },
            body: JSON.stringify({
              job_role: role,
              required_skills: skills,
              interview_type: type,
              difficulty: difficulty,
              number_of_questions: count,
              duration_minutes: duration,
              resume_id: targetResumeId || primaryResume?.id || null,
            }),
          });

          if (!resp.ok) {
            const errData = await resp.json().catch(() => ({}));
            const errMsg = errData.detail || `Server error (${resp.status})`;
            console.error("AI Interview Generation Backend Error:", errData);
            displayGenerationFailure(errMsg);
            return;
          }

          const sessionData = await resp.json();
          sessionId = sessionData.session_id;

          try {
            await fetch(`/api/v1/interviews/sessions/${sessionId}/start`, {
              method: "POST",
              headers: { "Authorization": `Bearer ${token}` }
            });
          } catch(startErr) {
            console.warn("Session start timestamp notice:", startErr);
          }

          localStorage.setItem("smarthire_active_session_id", sessionId);
          window.history.replaceState({}, "", `/live-mock-interview?session_id=${sessionId}`);

          activeInterviewMeta = sessionData;
          questions = sessionData.questions || [];
          submittedAnswers = [];
          currentQuestionIdx = 0;
          reviewingQuestionIdx = null;

          totalDurationSeconds = (sessionData.duration_minutes || duration) * 60;
          remainingSeconds = totalDurationSeconds;

          modalOverlay.style.display = "none";
          isStartingInterview = false;

          startCountdownTimer();
          initializeSpeechRecognition(true);
          renderCurrentQuestion();

        } catch(netErr) {
          console.error("AI Interview Generation Network Error:", netErr);
          displayGenerationFailure("Network connection error: " + netErr.message);
        }
      };
    }

    // -------------------------------------------------------------
    // COUNTDOWN TIMER ENGINE
    // -------------------------------------------------------------
    function startCountdownTimer() {
      if (timerInterval) clearInterval(timerInterval);

      function updateTimerUI() {
        const mins = Math.floor(Math.max(0, remainingSeconds) / 60);
        const secs = Math.max(0, remainingSeconds) % 60;
        const formatted = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
        const totalFormatted = `${Math.floor(totalDurationSeconds / 60)}:00`;

        if (timerDisplay) {
          timerDisplay.textContent = formatted;
          const totalSpan = timerDisplay.nextElementSibling;
          if (totalSpan) totalSpan.textContent = `/ ${totalFormatted}`;

          if (remainingSeconds < 300) {
            timerDisplay.classList.add("text-red-600", "font-bold");
          } else {
            timerDisplay.classList.remove("text-red-600");
          }
        }
      }

      updateTimerUI();
      timerInterval = setInterval(() => {
        if (!isTimerPaused && remainingSeconds > 0) {
          remainingSeconds--;
          updateTimerUI();

          if (remainingSeconds === 0) {
            clearInterval(timerInterval);
            alert("Time limit reached for this mock interview session! You can now finalize and submit your assessment.");
          }
        }
      }, 1000);
    }

    function showFinishConfirmationModal() {
      const answeredCount = submittedAnswers.length;
      const totalCount = questions.length;

      modalOverlay.style.display = "flex";
      modalOverlay.innerHTML = `
        <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 flex flex-col gap-4 border border-slate-200 text-slate-900 text-center animate-in fade-in zoom-in-95 duration-150">
          <div class="w-14 h-14 rounded-2xl bg-red-50 text-red-600 border border-red-100 flex items-center justify-center mx-auto shadow-xs">
            <span class="material-symbols-outlined text-[32px]">flag</span>
          </div>
          <div>
            <h3 class="text-[20px] font-bold text-slate-900">Finish Interview Session?</h3>
            <p class="text-[13.5px] text-slate-500 mt-1 leading-relaxed">
              You have completed <strong>${answeredCount} of ${totalCount}</strong> questions.
              Ending now will finalize your scores and generate your Candidate Assessment Report.
            </p>
          </div>
          <div class="flex items-center gap-3 pt-2">
            <button id="cancel-finish-btn" class="flex-1 py-2.5 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-[13px] font-semibold transition-colors">
              Continue Interview
            </button>
            <button id="confirm-finish-btn" class="flex-1 py-2.5 px-4 rounded-xl bg-red-600 text-white text-[13px] font-semibold shadow-sm hover:bg-red-700 transition-colors">
              Yes, Finish & Score
            </button>
          </div>
        </div>
      `;

      document.getElementById("cancel-finish-btn").onclick = () => {
        modalOverlay.style.display = "none";
      };

      document.getElementById("confirm-finish-btn").onclick = async () => {
        await finalizeInterviewAndShowConfirmation();
      };
    }

    // -------------------------------------------------------------
    // SPEECH RECOGNITION (Web Speech API) & Microphone Handling
    // -------------------------------------------------------------
    function updateMicUI(active) {
      if (!micBtn) return;
      const icon = micBtn.querySelector(".material-symbols-outlined");
      if (active) {
        micBtn.classList.remove("bg-slate-200", "text-slate-600", "border-slate-300");
        micBtn.classList.add("bg-primary", "text-white");
        if (icon) icon.innerText = "mic";
        micBtn.title = "Microphone Active (Click to Pause)";
        if (micStatusLabel) {
          micStatusLabel.className = "hidden md:inline text-xs font-semibold text-primary ml-2 flex items-center gap-1.5";
          micStatusLabel.innerHTML = '<span class="inline-block w-2 h-2 rounded-full bg-red-500 animate-pulse"></span> Microphone recording • Voice will transcribe into your response';
        }
      } else {
        micBtn.classList.remove("bg-primary", "text-white");
        micBtn.classList.add("bg-slate-200", "text-slate-600", "border-slate-300");
        if (icon) icon.innerText = "mic_off";
        micBtn.title = "Microphone Paused (Click to Start Recording)";
        if (micStatusLabel) {
          micStatusLabel.className = "hidden md:inline text-xs font-medium text-muted ml-2";
          micStatusLabel.innerText = "Microphone paused • Click mic icon to record voice or type below";
        }
      }
    }

    function initializeSpeechRecognition(startListening = true) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognition) {
        if (micStatusLabel) {
          micStatusLabel.className = "hidden md:inline text-xs font-medium text-amber-600 ml-2";
          micStatusLabel.innerText = "Voice recognition not supported in this browser • Type answer directly";
        }
        if (micBtn) {
          micBtn.title = "Speech recognition is not supported in this browser. Please type your answers.";
          micBtn.classList.add("opacity-60");
        }
        return;
      }

      try {
        if (recognition) {
          try { recognition.stop(); } catch(e){}
        }

        recognition = new SpeechRecognition();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = "en-US";

        recognition.onresult = (event) => {
          let interim = "";
          for (let i = event.resultIndex; i < event.results.length; ++i) {
            if (event.results[i].isFinal) {
              const resText = event.results[i][0].transcript.trim();
              if (resText) {
                currentTranscript = (currentTranscript + " " + resText).trim();
              }
            } else {
              interim += event.results[i][0].transcript;
            }
          }

          const combinedText = (currentTranscript + (interim ? " " + interim : "")).trim();
          const textInput = document.getElementById("candidate-answer-input");
          if (textInput && reviewingQuestionIdx === null) {
            textInput.value = combinedText;
            updateWordCountDisplay(combinedText);
          }
          updateTranscriptDisplay(combinedText);
        };

        recognition.onerror = (e) => {
          console.warn("Speech recognition notice:", e.error);
          if (e.error === "not-allowed" || e.error === "permission-denied") {
            isMicActive = false;
            updateMicUI(false);
            if (micStatusLabel) {
              micStatusLabel.className = "hidden md:inline text-xs font-semibold text-red-600 ml-2";
              micStatusLabel.innerText = "Microphone access blocked • Allow mic in browser permissions or type answer";
            }
          } else if (e.error === "audio-capture") {
            isMicActive = false;
            updateMicUI(false);
            if (micStatusLabel) {
              micStatusLabel.className = "hidden md:inline text-xs font-semibold text-red-600 ml-2";
              micStatusLabel.innerText = "No microphone hardware detected • Type answer directly";
            }
          }
        };

        recognition.onend = () => {
          if (isMicActive) {
            setTimeout(() => {
              try {
                if (isMicActive && recognition) recognition.start();
              } catch(err) {}
            }, 300);
          }
        };

        if (startListening && isMicActive) {
          try {
            recognition.start();
            updateMicUI(true);
          } catch(e){
            console.warn("Mic start notice:", e);
          }
        } else {
          updateMicUI(false);
        }
      } catch(err) {
        console.warn("Mic initialization notice:", err);
      }
    }

    if (micBtn) {
      micBtn.onclick = () => {
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognition) {
          alert("Speech recognition is not supported in this browser. You can type your answer in the text box directly.");
          return;
        }

        isMicActive = !isMicActive;
        updateMicUI(isMicActive);

        if (isMicActive) {
          try {
            if (!recognition) initializeSpeechRecognition(true);
            else recognition.start();
          } catch(e) {
            console.warn("Mic start notice:", e);
          }
        } else {
          try {
            recognition && recognition.stop();
          } catch(e) {
            console.warn("Mic stop notice:", e);
          }
        }
      };
    }

    function updateTranscriptDisplay(text) {
      const candidateBubble = document.querySelector("#transcript-feed div.rounded-2xl.rounded-tr-sm") ||
        document.querySelector("#transcript-feed > div:last-child .p-3.5");
      if (candidateBubble) {
        candidateBubble.innerText = text.trim() || "Listening actively to your voice input...";
      }
    }

    // -------------------------------------------------------------
    // QUESTION RENDERING & PROGRESS TRACKING
    // -------------------------------------------------------------
    function renderCurrentQuestion() {
      if (!questions || questions.length === 0) return;

      const isReview = reviewingQuestionIdx !== null;
      const activeIdx = isReview ? reviewingQuestionIdx : currentQuestionIdx;
      const q = questions[activeIdx];
      speechStartTime = Date.now();
      currentTranscript = "";

      // 1. Safely Update Question Text
      const qTextEl = document.getElementById("interview-question-text");
      if (qTextEl) {
        qTextEl.innerText = `“${q.question_text}”`;
      }

      // 2. Safely Update Question Badge
      const qBadgeEl = document.getElementById("interview-question-badge");
      if (qBadgeEl) {
        qBadgeEl.innerText = `Question ${activeIdx + 1} of ${questions.length}`;
      }

      // 3. Safely Update Topic / Category Badge
      const catBadgeEl = document.getElementById("interview-topic-badge");
      if (catBadgeEl) {
        catBadgeEl.innerText = `${q.category} • ${q.related_skill || 'Core Competency'}`;
      }

      const diffBadgeEl = document.getElementById("interview-difficulty-badge");
      if (diffBadgeEl) {
        diffBadgeEl.innerText = `Difficulty: ${q.difficulty || activeInterviewMeta?.difficulty || 'Medium'}`;
      }

      // 4. Update Interviewer Speech Bubble
      const aiBubble = document.querySelector("#transcript-feed div.rounded-2xl.rounded-tl-sm") ||
        Array.from(document.querySelectorAll("#transcript-feed div, #transcript-feed p")).find(el => (el.textContent || '').includes("Welcome to your"));
      if (aiBubble) {
        aiBubble.innerText = `To evaluate your ${q.related_skill || q.category} depth: ${q.question_text} Take a moment to frame your thoughts.`;
      }

      // 5. Update Progress Bar & Step Indicators
      const completedCount = submittedAnswers.length;
      const percent = Math.round((completedCount / questions.length) * 100);
      const progLabel = document.getElementById("interview-progress-label");
      const progPercent = document.getElementById("interview-progress-percent");
      const progBar = document.getElementById("interview-progress-bar-fill");
      if (progLabel) progLabel.innerText = isReview ? `Reviewing Question ${activeIdx + 1}` : `Active Question ${activeIdx + 1} of ${questions.length}`;
      if (progPercent) progPercent.innerText = `${percent}% Completed`;
      if (progBar) progBar.style.width = `${percent}%`;

      // 6. Render Step Pills
      const pillsContainer = document.getElementById("interview-step-pills");
      if (pillsContainer) {
        pillsContainer.innerHTML = "";
        questions.forEach((item, idx) => {
          const isAnswered = idx < submittedAnswers.length;
          const isCurrentlyViewing = idx === activeIdx;

          let pillClass = "bg-slate-100 text-slate-600";
          if (isCurrentlyViewing) {
            pillClass = "bg-primary text-white font-bold ring-2 ring-blue-300 shadow-xs";
          } else if (isAnswered) {
            pillClass = "bg-blue-100 text-primary font-semibold cursor-pointer hover:opacity-90";
          }

          const pill = document.createElement("button");
          pill.type = "button";
          pill.className = `px-2.5 py-1 rounded-lg text-[11px] transition-all flex items-center gap-1 ${pillClass}`;
          pill.innerHTML = `
            <span>Q${idx + 1}</span>
            ${isAnswered ? '<span class="material-symbols-outlined text-[13px]">check</span>' : ''}
          `;
          if (isAnswered || idx === currentQuestionIdx) {
            pill.onclick = () => {
              if (idx < submittedAnswers.length) {
                reviewingQuestionIdx = idx;
              } else {
                reviewingQuestionIdx = null;
              }
              renderCurrentQuestion();
            };
          }
          pillsContainer.appendChild(pill);
        });
      }

      // 7. Update Answer Text Input
      const textInput = document.getElementById("candidate-answer-input");
      const prevAnswer = submittedAnswers[activeIdx];
      if (textInput) {
        if (prevAnswer) {
          textInput.value = prevAnswer.transcript || "";
          textInput.readOnly = isReview;
          if (isReview) {
            textInput.classList.add("bg-slate-100", "opacity-90");
          } else {
            textInput.classList.remove("bg-slate-100", "opacity-90");
          }
        } else {
          textInput.value = "";
          textInput.readOnly = false;
          textInput.classList.remove("bg-slate-100", "opacity-90");
        }
        updateWordCountDisplay(textInput.value);
      }

      // 8. Update Previous Question Button State
      const prevBtn = document.getElementById("prev-question-btn");
      if (prevBtn) {
        prevBtn.disabled = activeIdx === 0;
      }

      // 9. Update Submit / Action Button
      if (submitBtn) {
        submitBtn.disabled = false;
        if (isReview) {
          submitBtn.innerHTML = `
            <span>Back to Active Question</span>
            <span class="material-symbols-outlined text-[16px]">arrow_forward</span>
          `;
        } else if (currentQuestionIdx === questions.length - 1) {
          submitBtn.innerHTML = `
            <span>Finish & Generate Report</span>
            <span class="material-symbols-outlined text-[16px]">check_circle</span>
          `;
        } else {
          submitBtn.innerHTML = `
            <span>Submit Response & Next</span>
            <span class="material-symbols-outlined text-[16px]">arrow_forward</span>
          `;
        }
        submitBtn.onclick = () => submitAnswerAndAdvance();
      }
    }

    function navigateToPreviousQuestion() {
      const activeIdx = reviewingQuestionIdx !== null ? reviewingQuestionIdx : currentQuestionIdx;
      if (activeIdx > 0) {
        reviewingQuestionIdx = activeIdx - 1;
        renderCurrentQuestion();
      }
    }

    // -------------------------------------------------------------
    // SUBMIT RESPONSE & ADVANCE
    // -------------------------------------------------------------
    let isSubmittingAnswer = false;

    async function submitAnswerAndAdvance() {
      if (reviewingQuestionIdx !== null) {
        reviewingQuestionIdx = null;
        renderCurrentQuestion();
        return;
      }

      if (!sessionId || questions.length === 0) {
        showConfigurationModal();
        return;
      }

      if (isSubmittingAnswer) return;

      const q = questions[currentQuestionIdx];
      const textInput = document.getElementById("candidate-answer-input");
      const typedAnswer = textInput ? textInput.value.trim() : "";
      const spokenAnswer = currentTranscript ? currentTranscript.trim() : "";
      const textToSubmit = typedAnswer || spokenAnswer;

      if (!textToSubmit) {
        alert("Please provide an answer before submitting. You can speak into your microphone or type your response in the answer box.");
        if (textInput) {
          textInput.focus();
          textInput.classList.add("ring-2", "ring-red-500", "bg-red-50");
          setTimeout(() => {
            textInput.classList.remove("ring-2", "ring-red-500", "bg-red-50");
          }, 2500);
        }
        return;
      }

      isSubmittingAnswer = true;
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = `
          <span class="material-symbols-outlined text-[16px] animate-spin">refresh</span>
          <span>Evaluating Answer...</span>
        `;
      }

      if (recognition && isMicActive) {
        try { recognition.stop(); } catch(e){}
      }

      const durationSecs = Math.min(600, Math.max(5, Math.round((Date.now() - speechStartTime) / 1000)));

      try {
        const ansResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/submit-answer`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify({
            question_id: q.id,
            question_text: q.question_text,
            category: q.category || "Technical",
            transcript: textToSubmit,
            duration_seconds: durationSecs,
          }),
        });

        if (!ansResp.ok) {
          const errData = await ansResp.json().catch(() => ({}));
          alert("Answer submission failed: " + (errData.detail || "Server error"));
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<span>Submit Response & Next</span><span class="material-symbols-outlined text-[16px]">arrow_forward</span>';
          }
          isSubmittingAnswer = false;
          return;
        }

        const ansData = await ansResp.json();
        const existingIdx = submittedAnswers.findIndex(a => a.question_id === q.id || a.question_text === q.question_text);
        if (existingIdx >= 0) {
          submittedAnswers[existingIdx] = ansData;
        } else {
          submittedAnswers.push(ansData);
        }

        currentTranscript = "";
        currentQuestionIdx++;
        reviewingQuestionIdx = null;

        if (currentQuestionIdx < questions.length) {
          renderCurrentQuestion();
          isSubmittingAnswer = false;
        } else {
          await finalizeInterviewAndShowConfirmation();
          isSubmittingAnswer = false;
        }
      } catch(err) {
        alert("Submission network error: " + err.message);
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = '<span>Submit Response & Next</span><span class="material-symbols-outlined text-[16px]">arrow_forward</span>';
        }
        isSubmittingAnswer = false;
      }
    }

    // -------------------------------------------------------------
    // FINAL CONFIRMATION & COMPLETION MODAL
    // -------------------------------------------------------------
    async function finalizeInterviewAndShowConfirmation() {
      if (timerInterval) clearInterval(timerInterval);
      if (recognition) {
        try { recognition.stop(); } catch(e){}
      }
      isMicActive = false;
      updateMicUI(false);

      modalOverlay.style.display = "flex";
      modalOverlay.innerHTML = `
        <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-8 flex flex-col items-center gap-4 border border-slate-200 text-center text-slate-900 animate-in fade-in zoom-in-95 duration-150">
          <div class="w-16 h-16 rounded-2xl bg-blue-50 text-primary border border-blue-100 flex items-center justify-center">
            <span class="material-symbols-outlined text-[36px] animate-spin">refresh</span>
          </div>
          <div>
            <h3 class="text-[20px] font-bold text-slate-900">Finalizing Mock Interview</h3>
            <p class="text-[13.5px] text-slate-500 mt-1">
              Synthesizing candidate rubrics, STAR criteria, and speaking cadence...
            </p>
          </div>
        </div>
      `;

      try {
        const compResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/complete`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}` }
        });

        if (!compResp.ok) {
          const errData = await compResp.json().catch(() => ({}));
          throw new Error(errData.detail || "Failed to finalize session.");
        }

        const report = await compResp.json();
        localStorage.removeItem("smarthire_active_session_id");

        const overallScore = Math.round(report.overall_score || 0);
        const avgWpm = Math.round(report.metrics?.average_wpm || report.speaking_pace_wpm || 135);
        const completedCount = submittedAnswers.length || questions.length;

        modalOverlay.style.display = "flex";
        modalOverlay.innerHTML = `
          <div class="bg-white max-w-lg w-full rounded-2xl shadow-2xl p-6 sm:p-8 flex flex-col gap-6 border border-slate-200 text-slate-900 text-center animate-in fade-in zoom-in-95 duration-200">
            <div class="w-16 h-16 rounded-full bg-emerald-50 text-emerald-600 border border-emerald-200 flex items-center justify-center mx-auto shadow-sm">
              <span class="material-symbols-outlined text-[36px]">check_circle</span>
            </div>

            <div>
              <div class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-semibold uppercase tracking-wider mb-2">
                <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
                Session Status: Completed
              </div>
              <h2 class="text-[24px] font-bold text-slate-900">Interview Completed!</h2>
              <p class="text-[14px] text-slate-600 mt-1 leading-relaxed">
                Great job! You have answered <strong>${completedCount} of ${questions.length}</strong> questions.
                Your interview has been stored as <strong>Completed</strong> and your assessment report is ready.
              </p>
            </div>

            <div class="grid grid-cols-3 gap-3 p-4 rounded-xl bg-slate-50 border border-slate-200 text-center">
              <div>
                <span class="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">AI Score</span>
                <span class="text-[22px] font-extrabold text-blue-600">${overallScore}%</span>
              </div>
              <div>
                <span class="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">Questions</span>
                <span class="text-[22px] font-extrabold text-slate-800">${completedCount}/${questions.length}</span>
              </div>
              <div>
                <span class="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">Speaking Pace</span>
                <span class="text-[22px] font-extrabold text-slate-800">${avgWpm} <span class="text-xs font-normal text-slate-400">WPM</span></span>
              </div>
            </div>

            <div class="flex flex-col sm:flex-row items-center gap-3 pt-1">
              <a href="/candidate-dashboard" class="w-full sm:flex-1 py-3 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-sm font-semibold transition-colors text-center">
                Return to Dashboard
              </a>
              <a href="/candidate-assessment-report?session_id=${sessionId}" class="w-full sm:flex-2 py-3 px-6 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-bold shadow-sm transition-all flex items-center justify-center gap-2">
                <span>View Full Assessment Report</span>
                <span class="material-symbols-outlined text-[18px]">arrow_forward</span>
              </a>
            </div>
          </div>
        `;
      } catch(err) {
        console.error("Finalization error:", err);
        modalOverlay.innerHTML = `
          <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 flex flex-col gap-4 border border-slate-200 text-slate-900 text-center animate-in fade-in zoom-in-95 duration-150">
            <div class="w-14 h-14 rounded-2xl bg-amber-50 text-amber-600 border border-amber-200 flex items-center justify-center mx-auto">
              <span class="material-symbols-outlined text-[32px]">warning</span>
            </div>
            <div>
              <h3 class="text-[18px] font-bold text-slate-900">Session Finalization Notice</h3>
              <p class="text-xs text-slate-500 mt-1 leading-relaxed">
                ${err.message || 'Could not complete session immediately.'}
              </p>
            </div>
            <div class="flex items-center gap-3 pt-2">
              <button id="retry-finalize-btn" class="flex-1 py-2.5 px-4 rounded-xl bg-blue-600 text-white text-xs font-semibold shadow-xs">
                Retry Finalize
              </button>
              <a href="/candidate-assessment-report?session_id=${sessionId}" class="flex-1 py-2.5 px-4 rounded-xl bg-slate-100 text-slate-700 text-xs font-semibold text-center">
                Go to Report
              </a>
            </div>
          </div>
        `;
        const retryBtn = document.getElementById("retry-finalize-btn");
        if (retryBtn) {
          retryBtn.onclick = () => finalizeInterviewAndShowConfirmation();
        }
      }
    }
  }
});
</script>
"""'''

updated_content = content[:start_pos] + new_script + content[end_pos:]
web_routes_path.write_text(updated_content, encoding="utf-8")
print("SUCCESS: Successfully replaced LIVE_INTERVIEW_SCRIPT with interactive live card setup.")

