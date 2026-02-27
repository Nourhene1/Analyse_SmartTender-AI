# app/routes/quiz_routes.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict

router = APIRouter(prefix="/quiz", tags=["Quiz"])


class QuizGenerateRequest(BaseModel):
    jobId: str
    titre: str
    description: str
    technologies: List[str] = []
    scores: Optional[Dict[str, float]] = None
    numQuestions: int = Field(default=25, ge=1, le=30)
    existingQuestions: List[str] = []  # ✅ Questions déjà existantes à éviter


class QuizOption(BaseModel):
    key: str
    text: str


class QuizQuestion(BaseModel):
    order: int
    question: str
    category: str
    difficulty: str
    options: List[QuizOption]
    correctAnswer: str
    explanation: str


class QuizGenerateResponse(BaseModel):
    jobId: str
    questions: List[QuizQuestion]
    totalQuestions: int


@router.post("/generate", response_model=QuizGenerateResponse)
async def generate_quiz(req: QuizGenerateRequest):
    """
    Génère un quiz technique basé sur une offre d'emploi.
    Évite les doublons avec les questions existantes.
    """
    from app.services.quiz_generator import generate_quiz_for_job

    try:
        print(f"🔍 Generating quiz for job: {req.titre} ({req.jobId})")
        print(f"   Technologies: {req.technologies}")
        print(f"   Questions: {req.numQuestions}")
        print(f"   Existing to avoid: {len(req.existingQuestions)}")

        questions = generate_quiz_for_job(
            job_data={
                "titre": req.titre,
                "description": req.description,
                "technologies": req.technologies,
                "scores": req.scores,
            },
            num_questions=req.numQuestions,
            existing_questions=req.existingQuestions,  # ✅ Passer les questions existantes
        )

        print(f"✅ Generated {len(questions)} questions")

        return QuizGenerateResponse(
            jobId=req.jobId,
            questions=questions,
            totalQuestions=len(questions),
        )

    except Exception as e:
        print(f"❌ Quiz generation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de la génération du quiz: {str(e)}",
        )