# app/services/ai/json_utils.py
import json
from fastapi import HTTPException
import json

def safe_json_parse(text: str) -> dict:
    text = text.strip()

    if "```" in text:
        text = text.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail=f"Invalid JSON from LLM: {text[:300]}"
        )
