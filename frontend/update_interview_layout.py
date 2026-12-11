from pathlib import Path

path = Path("src/App.jsx")
content = path.read_text(encoding="utf-8")

start_marker = '            <div className="interview-media-panel">'
end_marker = '      <button className="secondary-btn" onClick={onBack}>'

start = content.find(start_marker)
end = content.find(end_marker, start)

if start == -1 or end == -1:
    raise SystemExit("Could not find the expected interview room layout. No changes made.")

replacement = """      <div className="interview-focus-layout">
        <main className="interview-focus-main">
          <div className="interview-room-toolbar">
            <span>Question {currentIndex + 1} of {questions.length}</span>
            <span className="interview-progress">
              {questions.length > 0
                ? Math.round(((currentIndex + 1) / questions.length) * 100)
                : 0}% completed
            </span>
          </div>

          {expired && (
            <p className="error-message">
              Your interview time has expired. Please submit your answers.
            </p>
          )}

          {error && <p className="error-message">{error}</p>}

          {questions.length === 0 ? (
            <p>No questions are available for this interview.</p>
          ) : (
            <>
              <div className="interview-question-panel">
                <span>QUESTION {currentIndex + 1}</span>
                <h2>{currentQuestion?.question || currentQuestion}</h2>

                <div className="speech-controls">
                  <button
                    type="button"
                    className="primary-btn"
                    onClick={isDictating ? stopDictation : startDictation}
                    disabled={expired || saving}
                  >
                    {isDictating ? 'Stop Dictation' : 'Start Dictation'}
                  </button>
                  <span>
                    {isDictating
                      ? 'Listening... Speak now.'
                      : 'Click to answer using your voice.'}
                  </span>
                </div>

                {speechError && (
                  <p className="error-message">{speechError}</p>
                )}

                <textarea
                  rows={12}
                  value={
                    (answers[currentIndex] || '') +
                    (interimTranscript
                      ? `${answers[currentIndex] ? ' ' : ''}${interimTranscript}`
                      : '')
                  }
                  disabled={expired}
                  placeholder="Type your answer or click Start Dictation..."
                  onChange={(event) => {
                    setAnswers((previous) => ({
                      ...previous,
                      [currentIndex]: event.target.value,
                    }))
                    setInterimTranscript('')
                  }}
                />
              </div>

              <div className="interview-room-navigation">
                <button
                  className="secondary-btn"
                  disabled={currentIndex === 0 || saving}
                  onClick={() => goToQuestion(currentIndex - 1)}
                >
                  ← Previous
                </button>

                <span>
                  {saving ? 'Saving...' : 'Answers are saved when you navigate'}
                </span>

                {currentIndex < questions.length - 1 && (
                  <button
                    className="primary-btn"
                    disabled={saving}
                    onClick={() => goToQuestion(currentIndex + 1)}
                  >
                    Next →
                  </button>
                )}
              </div>
            </>
          )}
        </main>

        <aside className="interview-focus-sidebar">
          <div className="interview-sidebar-card">
            <div className="interview-sidebar-heading">
              <strong>Live Camera</strong>
              <span className={cameraOn ? 'media-status-active' : ''}>
                {cameraOn ? 'Camera On' : 'Camera Off'}
              </span>
            </div>

            <div className="interview-video-container">
              {cameraOn ? (
                <video
                  ref={videoRef}
                  autoPlay
                  muted
                  playsInline
                  className="interview-video"
                />
              ) : (
                <div className="interview-video-placeholder">
                  <span>📷</span>
                  <p>Camera is off</p>
                </div>
              )}
            </div>

            <div className="interview-media-controls">
              <button
                type="button"
                className="secondary-btn"
                onClick={cameraOn ? stopCamera : enableCamera}
              >
                {cameraOn ? 'Turn Camera Off' : 'Turn Camera On'}
              </button>

              <button
                type="button"
                className="secondary-btn"
                onClick={micOn ? stopMicrophone : enableMicrophone}
              >
                {micOn ? 'Mute Microphone' : 'Enable Microphone'}
              </button>

              <p>
                Camera: {cameraOn ? 'On' : 'Off'} · Microphone: {micOn ? 'On' : 'Off'}
              </p>

              {mediaError && (
                <p className="error-message">{mediaError}</p>
              )}
            </div>
          </div>

          <div className="interview-sidebar-card interview-timer-card">
            <span>TIME REMAINING</span>
            <strong className={remainingSeconds < 300 ? 'timer-warning' : ''}>
              {formatTime(remainingSeconds)}
            </strong>
          </div>

          {currentIndex === questions.length - 1 && questions.length > 0 && (
            <button
              className="primary-btn interview-submit-btn"
              disabled={saving}
              onClick={submitInterview}
            >
              {saving ? 'Submitting...' : 'Submit Interview'}
            </button>
          )}

          <button
            className="secondary-btn interview-exit-btn"
            onClick={onBack}
          >
            Exit Interview Room
          </button>
        </aside>
      </div>

"""

content = content[:start] + replacement + content[end:]
path.write_text(content, encoding="utf-8")
print("Interview room layout updated successfully.")
