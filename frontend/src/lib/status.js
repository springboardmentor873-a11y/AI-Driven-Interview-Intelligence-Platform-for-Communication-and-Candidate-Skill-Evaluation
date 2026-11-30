/**
 * Candidate-facing status presentation mapping.
 * Maps internal workflow and database states to user-friendly messages.
 */
export function formatStatus(status) {
  if (!status) return "";
  const normalized = String(status).toLowerCase().trim();
  const map = {
    pending: "Assessment in progress",
    in_progress: "Assessment in progress",
    completed: "Assessment completed",
    failed: "We couldn't complete your assessment",
    unanswered: "Not answered",
    answered: "Answered",
    saved: "Answer saved",
    evaluation_pending: "Feedback is being prepared",
    evaluation_failed: "Feedback could not be generated",
    "evaluation pending": "Feedback is being prepared",
    "evaluation failed": "Feedback could not be generated",
    uploaded_pending_parsing: "Analyzing document",
    parsed: "Ready",
    failed_ocr_required: "Text scan needed",
  };
  return (
    map[normalized] ||
    normalized.charAt(0).toUpperCase() + normalized.slice(1).replace(/_/g, " ")
  );
}
