import pytest
from pydantic import ValidationError
from app.observations import Observation,summarize,integrate_score

def sample(**overrides):
    return dict(duration_seconds=30,voiced_seconds=20,pause_count=2,pause_seconds=3,transcript='I test code and handle errors carefully',transcript_source='gemini',camera_samples=20,face_samples=18,forward_samples=12,audio_available=True,camera_available=True,**overrides)

def test_stale_answer_observations_excluded():
    result=summarize([{'question_index':0,'answer_snapshot':'old','observations':sample()}],['edited'])
    assert result['speech_answers']==0 and result['fluency_score'] is None

def test_missing_speech_does_not_penalize_scores():
    feedback={'communication':80,'relevance':90,'organization':70}
    assert integrate_score(feedback,summarize([],[]))==(80,82)

def test_camera_does_not_change_score():
    row={'question_index':0,'answer_snapshot':'answer','observations':sample()}
    observations=summarize([row],['answer'])
    original=integrate_score({'communication':80,'relevance':90,'organization':70},observations)
    row['observations'].update(camera_samples=0,face_samples=0,forward_samples=0,camera_available=False)
    assert integrate_score({'communication':80,'relevance':90,'organization':70},summarize([row],['answer']))==original

def test_impossible_or_nonfinite_signals_rejected():
    for values in [{'forward_samples':100},{'duration_seconds':float('nan')},{'pause_count':100}]:
        data=sample();data.update(values)
        with pytest.raises(ValidationError):Observation(**data)

def test_valid_measurements_are_reported():
    result=summarize([{'question_index':0,'answer_snapshot':'answer','observations':sample()}],['answer'])
    assert result['pause_count']==2 and result['face_visible_percent']==90
    assert result['approximately_forward_percent']==67 and result['speech_answers']==1
