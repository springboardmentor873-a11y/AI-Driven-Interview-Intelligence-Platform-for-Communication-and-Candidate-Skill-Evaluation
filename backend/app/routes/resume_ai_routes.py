
from groq import Groq
import traceback
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pypdf import PdfReader
from google import genai

from app.database import get_db
from app.models import Resume, ResumeSkill
from app.dependencies import get_current_user


load_dotenv()

router = APIRouter(
    prefix="/api/resume-ai",
    tags=["AI Resume Processing"]
)

BASE_DIR = Path(__file__).resolve().parents[2]


def get_resume_text(resume_path: Path):
    reader = PdfReader(str(resume_path))

    extracted_text = ""

    for page in reader.pages:
        extracted_text += (page.extract_text() or "") + "\n"

    extracted_text = extracted_text.strip()

    if not extracted_text:
        raise HTTPException(
            status_code=422,
            detail="No readable text found in the PDF"
        )

    return extracted_text, len(reader.pages)


def extract_skills_with_groq(prompt: str, api_key: str):
    """
    Extract resume skills using Groq as a backup AI provider.
    """

    print("Trying Groq as backup AI provider...")

    groq_client = Groq(api_key=api_key)

    completion = groq_client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an expert AI resume analyzer. "
                    "Extract only skills explicitly mentioned or "
                    "clearly demonstrated in the resume. "
                    "Never invent skills. Return valid JSON only."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
        max_completion_tokens=2048
    )

    response_text = completion.choices[0].message.content

    if not response_text:
        raise ValueError("Empty response received from Groq")

    print("Resume analysis successful using Groq")

    return response_text


@router.get("/extract-text")
def extract_resume_text(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != "candidate":
        raise HTTPException(
            status_code=403,
            detail="Only candidates can process resumes"
        )

    resume = db.query(Resume).filter(
        Resume.user_id == current_user.id
    ).first()

    if not resume:
        raise HTTPException(
            status_code=404,
            detail="Please upload your resume first"
        )

    resume_path = BASE_DIR / resume.file_path

    if not resume_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Resume file not found on server"
        )

    try:
        extracted_text, total_pages = get_resume_text(resume_path)

        return {
            "message": "Resume text extracted successfully",
            "resume_id": resume.id,
            "file_name": resume.file_name,
            "total_pages": total_pages,
            "extracted_text": extracted_text
        }

    except HTTPException:
        raise

    except Exception:
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail="Unable to extract text from the resume"
        )


@router.post("/extract-skills")
def extract_resume_skills(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != "candidate":
        raise HTTPException(
            status_code=403,
            detail="Only candidates can extract resume skills"
        )

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    groq_api_key = os.getenv("GROQ_API_KEY")

    if not gemini_api_key and not groq_api_key:
        raise HTTPException(
            status_code=500,
            detail="No AI provider API key is configured"
        )

    resume = db.query(Resume).filter(
        Resume.user_id == current_user.id
    ).first()

    if not resume:
        raise HTTPException(
            status_code=404,
            detail="Please upload your resume first"
        )

    resume_path = BASE_DIR / resume.file_path

    if not resume_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Resume file not found on server"
        )

    try:
        extracted_text, total_pages = get_resume_text(resume_path)

        prompt = f"""
You are an expert AI resume analyzer.

Analyze the following resume and extract skills that are
explicitly mentioned or clearly demonstrated in it.

Do not invent skills.
Do not assume a skill only because it is commonly used
with another technology.

Categorize the skills into these groups:

1. programming_languages
2. frameworks_and_libraries
3. databases
4. tools_and_platforms
5. core_concepts
6. soft_skills
7. other_skills

Return ONLY valid JSON in this exact structure:

{{
    "programming_languages": [],
    "frameworks_and_libraries": [],
    "databases": [],
    "tools_and_platforms": [],
    "core_concepts": [],
    "soft_skills": [],
    "other_skills": []
}}

Resume content:

{extracted_text}
"""

        response_text = None
        provider_used = None
        last_error = None

        # ==========================================
        # 1. PRIMARY PROVIDER: GEMINI
        # ==========================================

        if gemini_api_key:
            client = genai.Client(api_key=gemini_api_key)

            models_to_try = [
                "gemini-3.8-flash",
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite"
            ]

            for model_name in models_to_try:
                try:
                    print(f"Trying Gemini model: {model_name}")

                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config={
                            "temperature": 0.1,
                            "response_mime_type": "application/json"
                        }
                    )

                    if response and response.text:
                        response_text = response.text
                        provider_used = f"Gemini ({model_name})"

                        print(
                            f"Resume analysis successful using {model_name}"
                        )

                        break

                    raise ValueError(
                        "Empty response received from Gemini"
                    )

                except Exception as e:
                    last_error = e

                    print(
                        f"Gemini model {model_name} failed: {str(e)}"
                    )

                    # Try the next Gemini model.
                    continue

        # ==========================================
        # 2. VALIDATE GEMINI JSON
        # If invalid, Groq will be tried.
        # ==========================================

        skills_data = None

        if response_text:
            try:
                skills_data = json.loads(response_text)

                if not isinstance(skills_data, dict):
                    raise ValueError(
                        "Invalid skills response format"
                    )

            except (json.JSONDecodeError, ValueError) as e:
                print(
                    f"Gemini returned invalid JSON: {str(e)}"
                )

                response_text = None
                provider_used = None
                skills_data = None

        # ==========================================
        # 3. BACKUP PROVIDER: GROQ
        # ==========================================

        if skills_data is None and groq_api_key:
            try:
                print(
                    "Gemini unavailable. Switching to Groq..."
                )

                response_text = extract_skills_with_groq(
                    prompt,
                    groq_api_key
                )

                skills_data = json.loads(response_text)
                provider_used = "Groq"

                if not isinstance(skills_data, dict):
                    raise ValueError(
                        "Invalid skills response format from Groq"
                    )

            except Exception as e:
                last_error = e
                skills_data = None

                print(
                    f"Groq skill extraction failed: {str(e)}"
                )

        # ==========================================
        # 4. BOTH PROVIDERS FAILED
        # ==========================================

        if skills_data is None:
            print(
                "All AI providers failed:",
                repr(last_error)
            )

            raise HTTPException(
                status_code=503,
                detail=(
                    "AI resume analysis is temporarily unavailable. "
                    "Please try again later."
                )
            )

        # ==========================================
        # 5. VALIDATE SKILL CATEGORIES
        # ==========================================

        required_categories = [
            "programming_languages",
            "frameworks_and_libraries",
            "databases",
            "tools_and_platforms",
            "core_concepts",
            "soft_skills",
            "other_skills"
        ]

        for category in required_categories:
            if category not in skills_data:
                skills_data[category] = []

            if not isinstance(skills_data[category], list):
                raise ValueError(
                    f"Invalid skills format for category: {category}"
                )

        # ==========================================
        # 6. SAVE OR UPDATE SKILLS IN POSTGRESQL
        # ==========================================

        existing_skills = db.query(ResumeSkill).filter(
            ResumeSkill.resume_id == resume.id
        ).first()

        if existing_skills:
            existing_skills.skills = skills_data

        else:
            new_skills = ResumeSkill(
                resume_id=resume.id,
                user_id=current_user.id,
                skills=skills_data
            )

            db.add(new_skills)

        db.commit()

        print(
            f"Resume skills saved successfully using {provider_used}"
        )

        return {
            "message": "Resume skills extracted successfully",
            "resume_id": resume.id,
            "file_name": resume.file_name,
            "ai_provider": provider_used,
            "skills": skills_data
        }

    except HTTPException:
        db.rollback()
        raise

    except json.JSONDecodeError:
        db.rollback()

        raise HTTPException(
            status_code=502,
            detail="AI provider returned an invalid JSON response"
        )

    except Exception as e:
        db.rollback()

        print(
            "\n========== RESUME SKILL EXTRACTION ERROR =========="
        )
        print(f"Error Type: {type(e).__name__}")
        print(f"Error Message: {str(e)}")
        traceback.print_exc()
        print("===================================================\n")

        raise HTTPException(
            status_code=502,
            detail="Unable to analyze resume using AI providers"
        )


@router.get("/my-skills")
def get_my_resume_skills(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user.role != "candidate":
        raise HTTPException(
            status_code=403,
            detail="Only candidates can view resume skills"
        )

    resume = db.query(Resume).filter(
        Resume.user_id == current_user.id
    ).first()

    if not resume:
        raise HTTPException(
            status_code=404,
            detail="Please upload your resume first"
        )

    resume_skills = db.query(ResumeSkill).filter(
        ResumeSkill.resume_id == resume.id,
        ResumeSkill.user_id == current_user.id
    ).first()

    if not resume_skills:
        raise HTTPException(
            status_code=404,
            detail="Resume skills not extracted yet"
        )

    return {
        "message": "Resume skills fetched successfully",
        "resume_id": resume.id,
        "file_name": resume.file_name,
        "skills": resume_skills.skills,
        "created_at": resume_skills.created_at,
        "updated_at": resume_skills.updated_at
    }
