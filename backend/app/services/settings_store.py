from sqlalchemy.orm import Session

from ..models import PlatformSetting

DEFAULTS: dict[str, dict] = {
    "scoring_weights": {"communication": 0.30, "confidence": 0.25, "technical": 0.30, "professionalism": 0.15},
    "interview": {"adaptive_followups": True, "max_followups": 2, "default_time_per_question": 150,
                  "store_recordings": True},
    "ai": {"use_llm_grading": True, "use_llm_questions": True},
}


def get_setting(db: Session, key: str) -> dict:
    row = db.get(PlatformSetting, key)
    base = dict(DEFAULTS.get(key, {}))
    if row and isinstance(row.value, dict):
        base.update(row.value)
    return base


def set_setting(db: Session, key: str, value: dict) -> dict:
    row = db.get(PlatformSetting, key)
    if row:
        row.value = value
    else:
        db.add(PlatformSetting(key=key, value=value))
    db.commit()
    return get_setting(db, key)


def normalized_weights(db: Session) -> dict:
    w = get_setting(db, "scoring_weights")
    total = sum(float(v) for v in w.values()) or 1.0
    return {k: float(v) / total for k, v in w.items()}
