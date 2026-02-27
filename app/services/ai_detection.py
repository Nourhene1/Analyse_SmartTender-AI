# app/services/ai/ai_detection.py
from .groq_service import ask_llm_json
from fastapi import HTTPException


def analyze_ai_generated(cv_text: str) -> dict:
    """
    Detect if CV text is AI-generated
    """
    system_prompt = """
You are an AI assistant that detects whether a CV/resume text is likely AI-generated.
Return ONLY valid JSON.
{
  "isAIGenerated": true|false,
  "confidence": number between 0 and 1,
  "explanation": "short explanation"
}
"""

    user_prompt = f"""
Analyze this CV text and detect if it is AI-generated.

CV TEXT:
{cv_text[:8000]}
"""

    result = ask_llm_json(system_prompt, user_prompt)

    if "isAIGenerated" not in result or "confidence" not in result:
        raise HTTPException(
            status_code=500,
            detail="Invalid AI detection JSON schema"
        )

    return result