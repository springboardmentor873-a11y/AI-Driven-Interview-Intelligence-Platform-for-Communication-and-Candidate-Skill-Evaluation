import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.models.interview import InterviewSession
from app.models.user import User
from app.services.email_service import EmailNotificationService

logger = logging.getLogger("smarthire_ai.notifications")


class NotificationService:
    """Helper service for creating and syncing in-app notifications."""

    @staticmethod
    def create(
        db: Session,
        user_id: str,
        notification_type: str,
        title: str,
        message: str,
        session_id: Optional[str] = None,
        action_url: Optional[str] = None,
        commit: bool = True,
    ) -> Notification:
        note = Notification(
            user_id=user_id,
            session_id=session_id,
            notification_type=notification_type,
            title=title[:200],
            message=message,
            action_url=action_url,
            is_read=False,
        )
        db.add(note)
        if commit:
            db.commit()
            db.refresh(note)
        return note

    @staticmethod
    def notify_interview_completed(db: Session, session: InterviewSession) -> None:
        """Creates completion and assessment-available notifications for the candidate."""
        try:
            score_str = f"{round(float(session.overall_score or 0.0), 1)}/100"
            report_url = f"/candidate-assessment-report?session_id={session.id}"

            NotificationService.create(
                db=db,
                user_id=session.user_id,
                session_id=session.id,
                notification_type="interview_completed",
                title=f"Interview Completed: {session.role_title}",
                message=(
                    f"You completed your {session.difficulty} {session.role_title} mock interview "
                    f"with an overall score of {score_str}."
                ),
                action_url=report_url,
                commit=False,
            )
            NotificationService.create(
                db=db,
                user_id=session.user_id,
                session_id=session.id,
                notification_type="assessment_available",
                title="Assessment Report Ready",
                message=(
                    f"Your full AI evaluation, filler-word breakdown, and downloadable PDF report "
                    f"for {session.role_title} are now available."
                ),
                action_url=report_url,
                commit=False,
            )

            # Real Performance Improvement Alert: compare against previous completed interview
            prev_session = (
                db.query(InterviewSession)
                .filter(
                    InterviewSession.user_id == session.user_id,
                    InterviewSession.status == "completed",
                    InterviewSession.id != session.id,
                )
                .order_by(InterviewSession.completed_at.desc(), InterviewSession.created_at.desc())
                .first()
            )
            if prev_session and float(session.overall_score or 0.0) > float(prev_session.overall_score or 0.0):
                delta = round(float(session.overall_score) - float(prev_session.overall_score), 1)
                NotificationService.create(
                    db=db,
                    user_id=session.user_id,
                    session_id=session.id,
                    notification_type="performance_improvement",
                    title="Performance Improvement Alert!",
                    message=(
                        f"Great progress! Your score improved by +{delta} points "
                        f"(from {round(float(prev_session.overall_score), 1)} to {round(float(session.overall_score), 1)})."
                    ),
                    action_url="/analytics",
                    commit=False,
                )

            db.commit()

            # Optional SMTP email notification (no-op if EMAIL_ENABLED=false)
            user = db.query(User).filter(User.id == session.user_id).first()
            if user and user.email:
                EmailNotificationService.send_email(
                    to_email=user.email,
                    subject=f"SmartHire AI: Your {session.role_title} Interview Report Is Ready",
                    body_text=(
                        f"Hi {user.full_name or 'Candidate'},\n\n"
                        f"You completed your {session.difficulty} {session.role_title} mock interview "
                        f"with an overall score of {score_str}.\n\n"
                        f"Your detailed assessment and PDF report are ready in your dashboard.\n"
                    ),
                )
        except Exception as exc:
            db.rollback()
            logger.warning(f"Completion notification notice: {exc}")

    @staticmethod
    def notify_report_generated(db: Session, session: InterviewSession) -> None:
        """Creates a report_generated notification when a PDF report is generated."""
        try:
            existing = db.query(Notification).filter(
                Notification.user_id == session.user_id,
                Notification.session_id == session.id,
                Notification.notification_type == "report_generated",
            ).first()
            if not existing:
                NotificationService.create(
                    db=db,
                    user_id=session.user_id,
                    session_id=session.id,
                    notification_type="report_generated",
                    title=f"PDF Report Generated: {session.role_title}",
                    message=f"Your downloadable PDF performance report for {session.role_title} was generated.",
                    action_url=f"/candidate-assessment-report?session_id={session.id}",
                )
        except Exception as exc:
            db.rollback()
            logger.warning(f"Report notification notice: {exc}")

    @staticmethod
    def notify_new_feedback(db: Session, session: InterviewSession, overall_score: float, tier: str) -> None:
        """Creates a new-feedback notification when an evaluation is re-run or updated."""
        try:
            NotificationService.create(
                db=db,
                user_id=session.user_id,
                session_id=session.id,
                notification_type="new_feedback",
                title="New AI Feedback Available",
                message=(
                    f"Updated evaluation for {session.role_title}: "
                    f"{round(float(overall_score), 1)}/100 ({tier}). Review your personalized recommendations."
                ),
                action_url=f"/candidate-assessment-report?session_id={session.id}",
            )
        except Exception as exc:
            db.rollback()
            logger.warning(f"Feedback notification notice: {exc}")

    @staticmethod
    def sync_upcoming_reminders(db: Session, user_id: str) -> int:
        """
        Generates interview_reminder notifications for any scheduled sessions
        occurring within the next 24 hours (without duplicating existing reminders).
        """
        now = datetime.now(timezone.utc)
        horizon = now + timedelta(hours=24)

        sessions = db.query(InterviewSession).filter(
            InterviewSession.user_id == user_id,
            InterviewSession.status == "scheduled",
            InterviewSession.scheduled_at.isnot(None),
        ).all()

        created_count = 0
        for s in sessions:
            sched = s.scheduled_at
            if not sched:
                continue
            sched_utc = sched if sched.tzinfo is not None else sched.replace(tzinfo=timezone.utc)
            if now <= sched_utc <= horizon:
                existing = db.query(Notification).filter(
                    Notification.user_id == user_id,
                    Notification.session_id == s.id,
                    Notification.notification_type == "interview_reminder",
                ).first()
                if not existing:
                    NotificationService.create(
                        db=db,
                        user_id=user_id,
                        session_id=s.id,
                        notification_type="interview_reminder",
                        title=f"Upcoming Interview Reminder: {s.role_title}",
                        message=(
                            f"Your {s.difficulty} {s.role_title} mock interview is scheduled for "
                            f"{sched_utc.strftime('%Y-%m-%d %H:%M UTC')}."
                        ),
                        action_url=f"/live-mock-interview?session_id={s.id}",
                        commit=False,
                    )
                    created_count += 1

        if created_count > 0:
            db.commit()
        return created_count
