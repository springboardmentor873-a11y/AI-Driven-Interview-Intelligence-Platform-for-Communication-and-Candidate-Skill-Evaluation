"""Validate client measurements and make their scoring influence explicit."""
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Observation(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    duration_seconds: float=Field(ge=0,le=180)
    voiced_seconds: float=Field(ge=0,le=180)
    pause_count: int=Field(ge=0,le=150)
    pause_seconds: float=Field(ge=0,le=180)
    transcript: str=Field(max_length=4000)
    transcript_source: Literal['browser','gemini','none']
    camera_samples: int=Field(ge=0,le=400)
    face_samples: int=Field(ge=0,le=400)
    forward_samples: int=Field(ge=0,le=400)
    audio_available: bool
    camera_available: bool

    @model_validator(mode='after')
    def consistent(self):
        if self.voiced_seconds+self.pause_seconds>self.duration_seconds+1: raise ValueError('Impossible duration')
        if not self.forward_samples<=self.face_samples<=self.camera_samples: raise ValueError('Impossible samples')
        if self.pause_seconds+0.1<self.pause_count*1.2: raise ValueError('Impossible pauses')
        return self

def summarize(rows, answers):
    observations=[]
    for row in rows:
        index=row.get('question_index')
        if type(index) is not int or not 0<=index<len(answers) or row.get('answer_snapshot')!=answers[index]:continue
        try:o=Observation.model_validate(row['observations'])
        except (ValueError,KeyError,TypeError):continue
        observations.append((index,o))
    speech=[]
    for index,o in observations:
        if not o.audio_available or o.duration_seconds<5 or o.voiced_seconds<1 or o.transcript_source=='none':continue
        words=len(re.findall(r"\b[\w']+\b",o.transcript))
        if words<5:continue
        fillers=len(re.findall(r'\b(?:um|uh|erm|you know|i mean)\b',o.transcript,re.I))
        speech.append({'question':index+1,'words':words,'fillers':fillers,'seconds':o.duration_seconds,'pauses':o.pause_count,'pause_seconds':o.pause_seconds,'source':o.transcript_source})
    total_words=sum(s['words'] for s in speech);total_time=sum(s['seconds'] for s in speech)
    fillers=sum(s['fillers'] for s in speech)
    wpm=round(total_words*60/total_time) if total_time else None
    # A disclosed practice heuristic, not a validated hiring assessment.
    fluency=None
    if total_words:
        filler_score=max(0,100-1000*fillers/total_words)
        pace_score=max(0,100-(max(0,100-wpm,wpm-180)*1.5))
        fluency=round(.5*filler_score+.5*pace_score,1)
    samples=sum(o.camera_samples for _,o in observations if o.camera_available)
    faces=sum(o.face_samples for _,o in observations if o.camera_available)
    forward=sum(o.forward_samples for _,o in observations if o.camera_available)
    return {'source':'Client-reported, unverified practice measurements','speech_answers':len(speech),'words':total_words,'filler_count':fillers,'words_per_minute':wpm,'pause_count':sum(s['pauses'] for s in speech),'pause_seconds':round(sum(s['pause_seconds'] for s in speech),1),'fluency_score':fluency,'camera_samples':samples,'face_visible_percent':round(100*faces/samples) if samples else None,'approximately_forward_percent':round(100*forward/faces) if faces else None,'answers':speech}

def integrate_score(feedback, observations):
    original=feedback['communication'];fluency=observations['fluency_score']
    # Missing measurement never means a zero; camera and pauses are descriptive.
    communication=round(.8*original+.2*fluency,1) if fluency is not None else original
    score=round(.4*communication+.4*feedback['relevance']+.2*feedback['organization'],1)
    return communication,score
