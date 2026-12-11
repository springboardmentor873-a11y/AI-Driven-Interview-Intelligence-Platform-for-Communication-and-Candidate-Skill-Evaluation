
from sqlalchemy import text
from app.database.database import engine


def migrate():
    with engine.begin() as connection:

        # Confirm the required tables exist.
        required_tables = {
            "interview_sessions",
            "interview_answers",
            "interview_postings",
            "interview_attempts",
        }

        existing_tables = set(
            connection.execute(text("""
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
            """)).scalars()
        )

        missing = required_tables - existing_tables
        if missing:
            raise RuntimeError(
                f"Missing required tables: {sorted(missing)}"
            )

        # Add attempt_id while retaining legacy session_id.
        connection.execute(text("""
            ALTER TABLE interview_answers
            ADD COLUMN IF NOT EXISTS attempt_id INTEGER
            REFERENCES interview_attempts(id) ON DELETE CASCADE
        """))
       # Allow new answers to reference attempts without legacy sessions.
        connection.execute(text("""
            ALTER TABLE interview_answers
            ALTER COLUMN session_id DROP NOT NULL
        """))

        # Add an index for efficient attempt-based answer retrieval.
        connection.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_interview_answers_attempt_id
            ON interview_answers (attempt_id)
        """))
       # Add attempt-based answer uniqueness safely.
        connection.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = 'uq_interview_attempt_question'
                      AND conrelid = 'interview_answers'::regclass
                ) THEN
                    ALTER TABLE interview_answers
                    ADD CONSTRAINT uq_interview_attempt_question
                    UNIQUE (attempt_id, question_index);
                END IF;
            END
            $$;
        """))

        # Preserve each old session as a posting.
        connection.execute(text("""
            INSERT INTO interview_postings (
                id,
                recruiter_id,
                template_id,
                title,
                scheduled_at,
                duration_minutes,
                notes,
                questions_snapshot,
                is_published,
                status,
                created_at,
                updated_at
            )
            SELECT
                s.id,
                s.recruiter_id,
                s.template_id,
                s.title,
                s.scheduled_at,
                s.duration_minutes,
                s.notes,
                COALESCE(t.questions, '[]'::json),
                FALSE,
                CASE
                    WHEN s.status = 'cancelled' THEN 'archived'
                    ELSE 'published'
                END,
                s.created_at,
                s.updated_at
            FROM interview_sessions s
            LEFT JOIN interview_templates t
                ON t.id = s.template_id
            ON CONFLICT (id) DO NOTHING
        """))

        # Create one attempt for each original candidate.
        connection.execute(text("""
            INSERT INTO interview_attempts (
                posting_id,
                candidate_id,
                status,
                duration_minutes,
                started_at,
                completed_at,
                created_at,
                updated_at
            )
            SELECT
                s.id,
                s.candidate_id,
                s.status,
                s.duration_minutes,
                s.started_at,
                CASE
                    WHEN s.status = 'completed'
                    THEN s.updated_at
                    ELSE NULL
                END,
                s.created_at,
                s.updated_at
            FROM interview_sessions s
            ON CONFLICT (posting_id, candidate_id) DO NOTHING
        """))

        # Link old answers to their corresponding candidate attempts.
        connection.execute(text("""
            UPDATE interview_answers a
            SET attempt_id = ia.id
            FROM interview_attempts ia
            WHERE ia.posting_id = a.session_id
              AND ia.candidate_id = (
                  SELECT s.candidate_id
                  FROM interview_sessions s
                  WHERE s.id = a.session_id
              )
              AND a.attempt_id IS NULL
        """))

        # Ensure no old answer was left unmigrated.
        remaining = connection.execute(text("""
            SELECT COUNT(*)
            FROM interview_answers
            WHERE attempt_id IS NULL
        """)).scalar_one()

        if remaining:
            raise RuntimeError(
                f"{remaining} answers were not migrated. "
                "Transaction will be rolled back."
            )

        # Align sequences after preserving legacy IDs.
        connection.execute(text("""
            SELECT setval(
                pg_get_serial_sequence('interview_postings', 'id'),
                COALESCE((SELECT MAX(id) FROM interview_postings), 1),
                EXISTS (SELECT 1 FROM interview_postings)
            )
        """))

        connection.execute(text("""
            SELECT setval(
                pg_get_serial_sequence('interview_attempts', 'id'),
                COALESCE((SELECT MAX(id) FROM interview_attempts), 1),
                EXISTS (SELECT 1 FROM interview_attempts)
            )
        """))

        print("Migration verification:")

        for table in (
            "interview_postings",
            "interview_attempts",
            "interview_answers",
        ):
            count = connection.execute(
                text(f"SELECT COUNT(*) FROM {table}")
            ).scalar_one()
            print(f"{table}: {count}")

        print("All legacy answers successfully linked.")


if __name__ == "__main__":
    migrate()
    print("Interview architecture migration completed.")
