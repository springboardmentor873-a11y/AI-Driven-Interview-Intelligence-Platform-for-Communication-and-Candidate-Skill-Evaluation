from sqlalchemy import inspect, text
from app.database.database import engine

inspector = inspect(engine)
columns = [
    column["name"]
    for column in inspector.get_columns("interview_answers")
]

if "speech_metrics" in columns:
    print("speech_metrics column already exists. No changes needed.")
else:
    with engine.begin() as connection:
        connection.execute(text(
            "ALTER TABLE interview_answers "
            "ADD COLUMN speech_metrics JSON NULL"
        ))
    print("speech_metrics column added successfully.")

columns = [
    column["name"]
    for column in inspect(engine).get_columns("interview_answers")
]
print("Verified:", "speech_metrics" in columns)
