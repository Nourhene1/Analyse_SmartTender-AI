# app/api/routes/analyze_routes.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, List
from app.services.ai_detection import analyze_ai_generated
from app.services.job_matching import analyze_job_match

router = APIRouter(prefix="/analyze", tags=["Analysis"])


# =========================================================
# MODELS
# =========================================================

class AiDetectionRequest(BaseModel):
    candidatureId: str
    cvText: str


class JobMatchRequest(BaseModel):
    candidatureId: str
    cvText: str
    job: Dict          # doit contenir: titre, description, hardSkills[], softSkills[]
    extracted: Optional[Dict] = None


# =========================================================
# POST /analyze/ai-detection
# =========================================================
@router.post("/ai-detection")
def ai_detection(request: AiDetectionRequest):
    """
    Detect if CV is AI-generated
    """
    try:
        cv_text = request.cvText

        if not cv_text or len(cv_text.strip()) < 50:
            raise HTTPException(
                status_code=400,
                detail="CV text too short for analysis"
            )

        result = analyze_ai_generated(cv_text)

        return {
            "candidatureId": request.candidatureId,
            "isAIGenerated": result.get("isAIGenerated", False),
            "confidence":    result.get("confidence", 0.0),
            "explanation":   result.get("explanation", ""),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"AI detection failed: {str(e)}"
        )


# =========================================================
# POST /analyze/job-match
# =========================================================
@router.post("/job-match")
def job_match(request: JobMatchRequest):
    """
    Analyze job-candidate match.
    The `job` dict must include:
      - titre (str)
      - description (str)
      - hardSkills (list[str])
      - softSkills (list[str])
      - scores (dict, optional)
    """
    try:
        cv_text = request.cvText
        job     = request.job

        if not cv_text or len(cv_text.strip()) < 50:
            raise HTTPException(
                status_code=400,
                detail="CV text too short for analysis"
            )

        if not job.get("titre") and not job.get("description"):
            raise HTTPException(
                status_code=400,
                detail="Job title or description required"
            )

        # ✅ Validation softSkills / hardSkills
        if not job.get("hardSkills") and not job.get("softSkills"):
            technologies = job.get("technologies", [])
            job["hardSkills"] = technologies if isinstance(technologies, list) else []
            job["softSkills"] = []

        result = analyze_job_match(cv_text, job)

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Job match analysis failed: {str(e)}"
        )