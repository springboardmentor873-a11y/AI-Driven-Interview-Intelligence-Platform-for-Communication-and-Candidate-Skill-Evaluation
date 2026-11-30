

document.addEventListener("DOMContentLoaded", async () => {
  let token = localStorage.getItem("smarthire_token");

  // Create Modal Overlay for Setup, Preview, Confirmation, and Auth Prompt
  let modalOverlay = document.getElementById("interview-flow-modal");
  if (!modalOverlay) {
    modalOverlay = document.createElement("div");
    modalOverlay.id = "interview-flow-modal";
    modalOverlay.className = "fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto";
    document.body.appendChild(modalOverlay);
  }

  if (!token) {
    showAuthPromptModal();
    return;
  }

  initializeInterviewRoom();

  function showAuthPromptModal() {
    modalOverlay.style.display = "flex";
    modalOverlay.innerHTML = `
      <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 md:p-8 flex flex-col gap-5 border border-slate-200 text-slate-900 text-center">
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
          initializeInterviewRoom();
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

    // Safely queried with native browser APIs
    const submitBtn = document.getElementById("submit-response-btn") ||
      Array.from(document.querySelectorAll("button")).find(b => (b.textContent || '').includes("Submit Response"));
    const transcriptFeed = document.getElementById("transcript-feed");
    const timerDisplay = document.getElementById("session-timer");
    const pauseBtn = document.getElementById("pause-btn");
    const skipBtn = document.getElementById("skip-btn");
    const finishBtn = document.getElementById("finish-btn");
    const micBtn = document.getElementById("toggle-mic");

    // Inject Dedicated Candidate Text Answer Area and Progress Tracker into Active Question Card
    injectInterviewRoomComponents();

    // 1. Check for Active Session to Resume / Recover from Browser Refresh
    if (sessionId) {
      await checkAndResumeSession(sessionId);
    } else {
      showConfigurationModal();
    }

    // -------------------------------------------------------------
    // Component Injection: Text Answer Box & Progress Tracker
    // -------------------------------------------------------------
    function injectInterviewRoomComponents() {
      // 1. Progress Bar & Step Badges Container
      const questionCard = document.getElementById("interview-active-question-card") ||
        document.querySelector(".w-full.bg-surface-container-lowest.rounded-2xl.p-5, .w-full.bg-surface-container-lowest.rounded-2xl.p-5.sm\:p-6") ||
        Array.from(document.querySelectorAll("div.w-full.bg-surface-container-lowest, div.bg-card")).find(d => (d.textContent || '').includes("Question"));

      if (questionCard && !document.getElementById("interview-progress-bar-container")) {
        const progContainer = document.createElement("div");
        progContainer.id = "interview-progress-bar-container";
        progContainer.className = "flex flex-col gap-2 pb-3 mb-2 border-b border-outline-variant/20";
        progContainer.innerHTML = `
          <div class="flex items-center justify-between text-[12px] font-semibold text-on-surface-variant">
            <span id="interview-progress-label">Interview Progress</span>
            <span id="interview-progress-percent" class="text-primary font-bold">0% Completed</span>
          </div>
          <div class="w-full h-2 rounded-full bg-surface-container-highest overflow-hidden">
            <div id="interview-progress-bar-fill" class="h-full bg-primary rounded-full transition-all duration-300 relative" style="width: 0%;">
              <div class="absolute inset-0 bg-white/20 animate-pulse"></div>
            </div>
          </div>
          <div id="interview-step-pills" class="flex flex-wrap items-center gap-1.5 pt-1"></div>
        `;
        questionCard.insertBefore(progContainer, questionCard.firstChild);
      }

      // 2. Candidate Dedicated Text Answer Editor with Word Count
      const interactionStage = document.querySelector(".lg\:col-span-8, main .grid > div:first-child");
      if (interactionStage && !document.getElementById("candidate-text-editor-container")) {
        const editorBox = document.createElement("div");
        editorBox.id = "candidate-text-editor-container";
        editorBox.className = "w-full bg-surface-container-lowest rounded-2xl p-5 sm:p-6 shadow-sm flex flex-col gap-3 border border-outline-variant/30";
        editorBox.innerHTML = `
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-2">
              <span class="material-symbols-outlined text-[20px] text-primary">rate_review</span>
              <h3 class="font-headline-sm text-headline-sm text-on-surface font-semibold">Your Response (Voice or Typed)</h3>
            </div>
            <div class="flex items-center gap-2 text-[12px] text-on-surface-variant">
              <span id="answer-word-count" class="font-semibold text-primary">0 words</span>
              <span>•</span>
              <span id="answer-est-time">0s spoken</span>
            </div>
          </div>
          <textarea id="candidate-answer-input" rows="4"
            placeholder="Speak into your microphone or type your response here directly. Transcriptions from speech will appear in real-time..."
            class="w-full bg-surface-container-low rounded-xl p-3.5 text-on-surface placeholder:text-outline font-body-md text-[14px] leading-relaxed focus:outline-none focus:bg-surface-container-lowest focus:ring-2 focus:ring-primary/20 resize-none transition-all"></textarea>
          <div class="flex items-center justify-between pt-1">
            <div class="flex items-center gap-1.5 text-on-surface-variant font-caption text-[11px]">
              <span class="material-symbols-outlined text-[15px] text-primary">auto_awesome</span>
              <span>Refine your transcript before submitting to ensure full STAR criteria coverage.</span>
            </div>
            <div class="flex items-center gap-2">
              <button type="button" id="clear-answer-btn" class="font-label-sm text-[12px] text-secondary hover:text-error transition-colors">
                Clear Input
              </button>
            </div>
          </div>
        `;

        if (questionCard && questionCard.nextSibling) {
          interactionStage.insertBefore(editorBox, questionCard.nextSibling);
        } else if (interactionStage) {
          interactionStage.appendChild(editorBox);
        }
      }

      // Unconditionally attach listeners to candidate answer editor & clear button
      const answerInput = document.getElementById("candidate-answer-input");
      if (answerInput) {
        answerInput.oninput = () => {
          updateWordCountDisplay(answerInput.value);
        };
      }

      const clearBtn = document.getElementById("clear-answer-btn");
      if (clearBtn) {
        clearBtn.onclick = () => {
          if (answerInput) {
            answerInput.value = "";
            currentTranscript = "";
            updateWordCountDisplay("");
          }
        };
      }

      // 3. Add Previous Question Button in Bottom Control Bar
      const submitBtnEl = document.getElementById("submit-response-btn") ||
        Array.from(document.querySelectorAll("button")).find(b => (b.textContent || '').includes("Submit Response"));
      const submitContainer = submitBtnEl?.parentNode;
      if (submitContainer && !document.getElementById("prev-question-btn")) {
        const prevBtn = document.createElement("button");
        prevBtn.id = "prev-question-btn";
        prevBtn.type = "button";
        prevBtn.className = "flex items-center justify-center gap-1.5 px-4 py-3 rounded-xl bg-surface-container hover:bg-surface-container-high text-on-surface font-label-md text-[13px] font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed";
        prevBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px]">arrow_back</span>
          <span>Previous</span>
        `;
        prevBtn.disabled = true;
        prevBtn.onclick = () => navigateToPreviousQuestion();
        submitContainer.insertBefore(prevBtn, submitContainer.firstChild);
      }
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
              showConfigurationModal();
              return;
            }
            window.location.href = `/candidate-assessment-report?session_id=${id}`;
            return;
          }

          activeInterviewMeta = sessionState;
          questions = sessionState.questions || [];
          if (questions.length === 0) {
            localStorage.removeItem("smarthire_active_session_id");
            showConfigurationModal();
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
          initializeSpeechRecognition();
          renderCurrentQuestion();
          return;
        } else {
          localStorage.removeItem("smarthire_active_session_id");
          showConfigurationModal();
          return;
        }
      } catch(e) {
        console.warn("Session resume notice:", e);
        localStorage.removeItem("smarthire_active_session_id");
        showConfigurationModal();
        return;
      }

      await loadAndShowPreview(id);
    }

    // -------------------------------------------------------------
    // Interview Configuration Modal & Starting Workflow
    // -------------------------------------------------------------
    async function showConfigurationModal() {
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
        <div class="bg-white max-w-xl w-full rounded-2xl shadow-xl p-6 md:p-8 flex flex-col gap-5 border border-slate-200 text-slate-900 max-h-[92vh] overflow-y-auto">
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
            <button id="close-modal-btn" class="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors" title="Back to Dashboard">
              <span class="material-symbols-outlined text-[20px]">close</span>
            </button>
          </div>

          <div class="px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-primary text-xs font-semibold flex items-center gap-2">
            <span class="material-symbols-outlined text-[16px]">description</span>
            <span>${resumePillText}</span>
          </div>

          <!-- Validation & Generation Error Banner -->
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

            <!-- Live Status Feedback during Generation -->
            <div id="cfg-status-message" class="hidden p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary text-xs font-semibold flex items-center gap-2">
              <span class="material-symbols-outlined text-[18px] animate-spin">sync</span>
              <span id="cfg-status-text">Synthesizing personalized AI questions...</span>
            </div>

            <!-- Start Interview Submit Button -->
            <button type="submit" id="start-interview-btn" class="mt-2 w-full py-3.5 px-5 rounded-xl bg-primary text-white font-bold text-sm shadow-sm hover:bg-primary-hover active:scale-[0.99] transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed">
              <span class="material-symbols-outlined text-[20px]">play_arrow</span>
              <span id="start-btn-label">Start Interview</span>
            </button>
          </form>
        </div>
      `;

      let isStartingInterview = false;

      document.getElementById("close-modal-btn").onclick = () => {
        window.location.href = "/candidate-dashboard";
      };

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
          <span class="material-symbols-outlined text-[20px]">play_arrow</span>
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
          <span class="material-symbols-outlined text-[20px]">play_arrow</span>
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

        // 1. Accidental duplicate session prevention
        if (isStartingInterview) return;

        // 2. Client-side field validation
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

        // Lock form to prevent accidental duplicate submission
        isStartingInterview = true;
        startBtn.disabled = true;
        startBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px] animate-spin">sync</span>
          <span>Starting Interview...</span>
        `;
        statusBox.classList.remove("hidden");
        statusText.innerText = "Analyzing candidate profile & synthesizing AI questions...";

        setTimeout(() => {
          if (isStartingInterview) statusText.innerText = "Calibrating role rubrics and technical criteria...";
        }, 600);

        try {
          // STEP 3: Generate Interview via Backend API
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

          // Transition session to in_progress
          try {
            await fetch(`/api/v1/interviews/sessions/${sessionId}/start`, {
              method: "POST",
              headers: { "Authorization": `Bearer ${token}` }
            });
          } catch(startErr) {
            console.warn("Session start timestamp notice:", startErr);
          }

          // STEP 4: Open the Interview Room
          localStorage.setItem("smarthire_active_session_id", sessionId);
          window.history.replaceState({}, "", `/live-mock-interview?session_id=${sessionId}`);

          activeInterviewMeta = sessionData;
          questions = sessionData.questions || [];
          submittedAnswers = [];
          currentQuestionIdx = 0;
          reviewingQuestionIdx = null;

          totalDurationSeconds = (sessionData.duration_minutes || duration) * 60;
          remainingSeconds = totalDurationSeconds;

          // Dismiss configuration modal
          modalOverlay.style.display = "none";
          isStartingInterview = false;

          // Start active session engines
          startCountdownTimer();
          initializeSpeechRecognition();
          renderCurrentQuestion();

        } catch(netErr) {
          console.error("AI Interview Generation Network Error:", netErr);
          displayGenerationFailure("Network connection error: " + netErr.message);
        }
      };
    }

    // -------------------------------------------------------------
    // Interview Preview Modal
    // -------------------------------------------------------------
    async function loadAndShowPreview(id) {
      try {
        const resp = await fetch(`/api/v1/interviews/${id}/preview`, {
          headers: { "Authorization": `Bearer ${token}` }
        });
        if (!resp.ok) {
          showConfigurationModal();
          return;
        }

        const preview = await resp.json();
        activeInterviewMeta = preview;
        questions = preview.questions || [];
        submittedAnswers = [];
        currentQuestionIdx = 0;
        totalDurationSeconds = (preview.duration_minutes || 30) * 60;
        remainingSeconds = totalDurationSeconds;

        const questionsListHtml = questions.map((q, idx) => `
          <div class="p-3.5 rounded-xl bg-slate-50 flex flex-col gap-1.5 border border-slate-200 text-left">
            <div class="flex items-center justify-between text-[11px] font-semibold text-slate-500">
              <span class="px-2 py-0.5 rounded-md bg-white border border-slate-200 text-blue-600 font-medium">Question ${idx + 1} • ${q.category}</span>
              <span class="text-slate-400">${q.related_skill || 'Core Competency'}</span>
            </div>
            <p class="text-[13.5px] text-slate-900 leading-snug">“${q.question_text}”</p>
          </div>
        `).join("");

        modalOverlay.style.display = "flex";
        modalOverlay.innerHTML = `
          <div class="bg-white max-w-2xl w-full rounded-2xl shadow-xl p-6 md:p-8 flex flex-col gap-5 border border-slate-200 text-slate-900 max-h-[90vh] overflow-y-auto">
            <div class="flex items-start justify-between">
              <div>
                <div class="flex items-center gap-2 mb-1">
                  <span class="px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-[11px] font-bold uppercase tracking-wider">
                    ${(preview.interview_type || 'MIXED').toUpperCase()} INTERVIEW
                  </span>
                  <span class="px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 border border-slate-200 text-[11px] font-semibold">
                    ${preview.difficulty}
                  </span>
                </div>
                <h2 class="text-[22px] font-bold text-slate-900">${preview.title}</h2>
                <p class="text-xs text-slate-500">Target Role: <strong class="text-slate-800">${preview.job_role}</strong></p>
              </div>
              <button id="close-preview-btn" class="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors">
                <span class="material-symbols-outlined text-[20px]">close</span>
              </button>
            </div>

            <div class="grid grid-cols-3 gap-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
              <div>
                <span class="text-[11px] text-slate-400 block font-medium">Total Questions</span>
                <span class="text-[16px] font-bold text-slate-900">${preview.number_of_questions}</span>
              </div>
              <div>
                <span class="text-[11px] text-slate-400 block font-medium">Est. Duration</span>
                <span class="text-[16px] font-bold text-blue-600">${preview.duration_minutes} Mins</span>
              </div>
              <div>
                <span class="text-[11px] text-slate-400 block font-medium">AI Engine</span>
                <span class="text-[16px] font-bold text-slate-700">${preview.ai_provider}</span>
              </div>
            </div>

            <div class="flex flex-col gap-2.5">
              <div class="flex items-center justify-between">
                <span class="text-[13px] font-semibold text-slate-900">Curated Question Sequence</span>
                <span class="text-[11px] text-slate-400 flex items-center gap-1">
                  <span class="material-symbols-outlined text-[14px] text-blue-600">lock</span> Rubrics hidden until submission
                </span>
              </div>
              <div class="flex flex-col gap-2 max-h-60 overflow-y-auto pr-1">
                ${questionsListHtml}
              </div>
            </div>

            <div class="p-3 rounded-xl bg-blue-50 border border-blue-200 text-blue-700 text-[11px] leading-relaxed flex items-center gap-2">
              <span class="material-symbols-outlined text-[18px]">verified_user</span>
              <span>Microphone audio and speech cadence will be analyzed in real-time using STAR criteria upon starting.</span>
            </div>

            <div class="flex items-center gap-3 pt-2">
              <button id="reconfigure-btn" class="flex-1 py-2.5 px-4 rounded-xl bg-slate-100 text-slate-700 text-[13px] font-medium hover:bg-slate-200 transition-all">
                Reconfigure
              </button>
              <button id="start-interview-btn" class="flex-2 py-3 px-6 rounded-xl bg-blue-600 text-white text-[14px] font-semibold shadow-sm hover:bg-blue-700 active:scale-[0.99] transition-all flex items-center justify-center gap-2">
                <span class="material-symbols-outlined text-[18px]">play_arrow</span>
                <span>Start Interview Now</span>
              </button>
            </div>
          </div>
        `;

        document.getElementById("close-preview-btn").onclick = () => {
          window.location.href = "/candidate-dashboard";
        };
        document.getElementById("reconfigure-btn").onclick = () => {
          showConfigurationModal();
        };
        document.getElementById("start-interview-btn").onclick = async () => {
          try {
            await fetch(`/api/v1/interviews/sessions/${sessionId}/start`, {
              method: "POST",
              headers: { "Authorization": `Bearer ${token}` }
            });
          } catch(e) {
            console.warn("Session start API call:", e);
          }
          modalOverlay.style.display = "none";
          startCountdownTimer();
          initializeSpeechRecognition();
          renderCurrentQuestion();
        };
      } catch(err) {
        console.error("Preview load error:", err);
        showConfigurationModal();
      }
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
            timerDisplay.classList.add("text-error", "font-bold");
          } else {
            timerDisplay.classList.remove("text-error");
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

    if (pauseBtn) {
      pauseBtn.onclick = () => {
        isTimerPaused = !isTimerPaused;
        const pauseIcon = pauseBtn.querySelector(".material-symbols-outlined");
        const pauseLabel = pauseBtn.querySelector("span:not(.material-symbols-outlined)");
        if (isTimerPaused) {
          pauseBtn.classList.add("bg-secondary-container", "text-on-secondary-container");
          if (pauseIcon) pauseIcon.innerText = "play_arrow";
          if (pauseLabel) pauseLabel.innerText = "Resume";
        } else {
          pauseBtn.classList.remove("bg-secondary-container", "text-on-secondary-container");
          if (pauseIcon) pauseIcon.innerText = "pause";
          if (pauseLabel) pauseLabel.innerText = "Pause";
        }
      };
    }

    if (skipBtn) {
      skipBtn.onclick = () => {
        if (confirm("Skip this question and move to the next topic?")) {
          currentQuestionIdx = Math.min(questions.length - 1, currentQuestionIdx + 1);
          reviewingQuestionIdx = null;
          renderCurrentQuestion();
        }
      };
    }

    if (finishBtn) {
      finishBtn.onclick = () => showFinishConfirmationModal();
    }

    function showFinishConfirmationModal() {
      const answeredCount = submittedAnswers.length;
      const totalCount = questions.length;

      modalOverlay.style.display = "flex";
      modalOverlay.innerHTML = `
        <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 flex flex-col gap-4 border border-slate-200 text-slate-900 text-center">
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
    const micStatusLabel = document.getElementById("mic-status-label");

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

    function initializeSpeechRecognition() {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognition) {
        if (micStatusLabel) {
          micStatusLabel.className = "hidden md:inline text-xs font-medium text-amber-600 ml-2";
          micStatusLabel.innerText = "Voice recognition not supported in this browser • Type answer directly";
        }
        if (micBtn) {
          micBtn.title = "Speech recognition is not supported in this browser. Please type your answers.";
          micBtn.classList.add("opacity-50", "cursor-not-allowed");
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
          } else if (e.error === "no-speech") {
            if (micStatusLabel && isMicActive) {
              micStatusLabel.className = "hidden md:inline text-xs font-semibold text-primary ml-2 flex items-center gap-1.5";
              micStatusLabel.innerHTML = '<span class="inline-block w-2 h-2 rounded-full bg-red-500 animate-pulse"></span> Listening actively • Speak clearly into your mic';
            }
          }
        };

        recognition.onend = () => {
          // Auto-resume recognition if mic remains active (browsers stop on silence)
          if (isMicActive) {
            setTimeout(() => {
              try {
                if (isMicActive && recognition) recognition.start();
              } catch(err) {}
            }, 300);
          }
        };

        if (isMicActive) {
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
          alert("Speech recognition is not supported in this browser. You can type your answer in the text box below.");
          return;
        }

        isMicActive = !isMicActive;
        updateMicUI(isMicActive);

        if (isMicActive) {
          try {
            if (!recognition) initializeSpeechRecognition();
            recognition && recognition.start();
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

      // 1. Update Title in Header
      const titleEl = document.querySelector("h1.font-headline-sm");
      if (titleEl && activeInterviewMeta) {
        titleEl.innerText = activeInterviewMeta.title || `${activeInterviewMeta.job_role || 'Mock'} Interview`;
      }

      // 2. Safely Update Question Text
      const qTextEl = document.getElementById("interview-question-text");
      if (qTextEl) {
        qTextEl.innerText = `“${q.question_text}”`;
      } else {
        const qTextElements = Array.from(document.querySelectorAll("p, h2, h3, .question-text")).filter(p =>
          p.classList.contains("question-text") ||
          p.classList.contains("font-headline-sm") ||
          (p.textContent && p.textContent.includes("Can you walk me through"))
        );
        qTextElements.forEach(el => { el.innerText = `“${q.question_text}”`; });
      }

      // 3. Safely Update Question Badge
      const qBadgeEl = document.getElementById("interview-question-badge");
      if (qBadgeEl) {
        qBadgeEl.innerText = `Question ${activeIdx + 1} of ${questions.length}`;
      } else {
        const qBadgeElements = Array.from(document.querySelectorAll("span, .question-badge")).filter(sp =>
          sp.classList.contains("question-badge") ||
          (sp.textContent && /Question \d+ of \d+/i.test(sp.textContent))
        );
        qBadgeElements.forEach(el => { el.innerText = `Question ${activeIdx + 1} of ${questions.length}`; });
      }

      // 4. Safely Update Topic / Category Badge
      const catBadgeEl = document.getElementById("interview-topic-badge");
      if (catBadgeEl) {
        catBadgeEl.innerText = `${q.category} • ${q.related_skill || 'Core Competency'}`;
      } else {
        const catBadgeElements = Array.from(document.querySelectorAll("span, .topic-badge")).filter(sp =>
          sp.classList.contains("topic-badge") ||
          (sp.textContent && (sp.textContent.includes("System Architecture") || sp.textContent.includes("Core Competency") || sp.textContent.includes("Technical Depth") || sp.textContent.includes("Behavioral")))
        );
        catBadgeElements.forEach(el => { el.innerText = `${q.category} • ${q.related_skill || 'Core Competency'}`; });
      }

      const diffBadgeEl = document.getElementById("interview-difficulty-badge");
      if (diffBadgeEl) {
        diffBadgeEl.innerText = `Difficulty: ${q.difficulty || activeInterviewMeta?.difficulty || 'Medium'}`;
      }

      // 5. Update Interviewer Speech Bubble
      const aiBubble = document.querySelector("#transcript-feed div.rounded-2xl.rounded-tl-sm") ||
        Array.from(document.querySelectorAll("#transcript-feed div, #transcript-feed p")).find(el => (el.textContent || '').includes("To evaluate your"));
      if (aiBubble) {
        aiBubble.innerText = `To evaluate your ${q.related_skill || q.category} depth: ${q.question_text} Take a moment to frame your thoughts.`;
      }

      // 6. Update Progress Bar & Step Indicators
      const completedCount = submittedAnswers.length;
      const percent = Math.round((completedCount / questions.length) * 100);
      const progLabel = document.getElementById("interview-progress-label");
      const progPercent = document.getElementById("interview-progress-percent");
      const progBar = document.getElementById("interview-progress-bar-fill");
      if (progLabel) progLabel.innerText = isReview ? `Reviewing Question ${activeIdx + 1}` : `Active Question ${activeIdx + 1} of ${questions.length}`;
      if (progPercent) progPercent.innerText = `${percent}% Completed`;
      if (progBar) progBar.style.width = `${percent}%`;

      // Render Step Pills
      const pillsContainer = document.getElementById("interview-step-pills");
      if (pillsContainer) {
        pillsContainer.innerHTML = "";
        questions.forEach((item, idx) => {
          const isAnswered = idx < submittedAnswers.length;
          const isCurrentActive = idx === currentQuestionIdx && !isReview;
          const isCurrentlyViewing = idx === activeIdx;

          let pillClass = "bg-surface-container-low text-on-surface-variant";
          if (isCurrentlyViewing) {
            pillClass = "bg-primary text-on-primary font-bold ring-2 ring-primary-fixed shadow-xs";
          } else if (isAnswered) {
            pillClass = "bg-primary-fixed text-on-primary-fixed font-semibold cursor-pointer hover:opacity-90";
          }

          const pill = document.createElement("button");
          pill.type = "button";
          pill.className = `px-2.5 py-1 rounded-lg font-label-sm text-[11px] transition-all flex items-center gap-1 ${pillClass}`;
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
            textInput.classList.add("bg-surface-bright", "opacity-90");
          } else {
            textInput.classList.remove("bg-surface-bright", "opacity-90");
          }
        } else {
          textInput.value = "";
          textInput.readOnly = false;
          textInput.classList.remove("bg-surface-bright", "opacity-90");
        }
        updateWordCountDisplay(textInput.value);
      }

      // 8. Update Previous Question Button State
      const prevBtn = document.getElementById("prev-question-btn");
      if (prevBtn) {
        prevBtn.disabled = activeIdx === 0;
      }

      // 9. Update Submit / Action Button
      const actualSubmitBtn = document.getElementById("submit-response-btn") ||
        Array.from(document.querySelectorAll("button")).find(b => (b.textContent || '').includes("Submit Response"));
      if (actualSubmitBtn) {
        actualSubmitBtn.disabled = false;
        if (isReview) {
          actualSubmitBtn.innerHTML = `
            <span>Back to Active Question</span>
            <span class="material-symbols-outlined text-[18px]">arrow_forward</span>
          `;
        } else if (currentQuestionIdx === questions.length - 1) {
          actualSubmitBtn.innerHTML = `
            <span>Finish & Generate Report</span>
            <span class="material-symbols-outlined text-[18px]">check_circle</span>
          `;
        } else {
          actualSubmitBtn.innerHTML = `
            <span>Submit Response & Next</span>
            <span class="material-symbols-outlined text-[18px]">arrow_forward</span>
          `;
        }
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

    const activeSubmitBtn = document.getElementById("submit-response-btn") ||
      Array.from(document.querySelectorAll("button")).find(b => (b.textContent || '').includes("Submit Response"));

    if (activeSubmitBtn) {
      activeSubmitBtn.onclick = async () => {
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
        const answerInput = document.getElementById("candidate-answer-input");
        const typedAnswer = answerInput ? answerInput.value.trim() : "";
        const spokenAnswer = currentTranscript ? currentTranscript.trim() : "";
        const textToSubmit = typedAnswer || spokenAnswer;

        // Validation: Candidate must provide an authentic typed or spoken answer
        if (!textToSubmit) {
          alert("Please provide an answer before submitting. You can speak into your microphone or type your response in the answer box.");
          if (answerInput) {
            answerInput.focus();
            answerInput.classList.add("ring-2", "ring-red-500", "bg-red-50/30");
            setTimeout(() => {
              answerInput.classList.remove("ring-2", "ring-red-500", "bg-red-50/30");
            }, 3000);
          }
          return;
        }

        // Lock submission to prevent accidental duplicate entries
        isSubmittingAnswer = true;
        activeSubmitBtn.disabled = true;
        activeSubmitBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px] animate-spin">refresh</span>
          <span>Evaluating AI Rubric...</span>
        `;

        // Temporarily pause speech recognition while submitting
        if (recognition && isMicActive) {
          try { recognition.stop(); } catch(e){}
        }

        const durationSecs = Math.max(5, Math.round((Date.now() - speechStartTime) / 1000));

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
            activeSubmitBtn.disabled = false;
            activeSubmitBtn.innerHTML = '<span>Submit Response & Next</span><span class="material-symbols-outlined text-[18px]">arrow_forward</span>';
            isSubmittingAnswer = false;
            return;
          }

          const ansData = await ansResp.json();

          // Maintain submitted answers list without duplicates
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
          activeSubmitBtn.disabled = false;
          activeSubmitBtn.innerHTML = '<span>Submit Response & Next</span><span class="material-symbols-outlined text-[18px]">arrow_forward</span>';
          isSubmittingAnswer = false;
        }
      };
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
        <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-8 flex flex-col items-center gap-4 border border-slate-200 text-center text-slate-900">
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
          <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 flex flex-col gap-4 border border-slate-200 text-slate-900 text-center">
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

