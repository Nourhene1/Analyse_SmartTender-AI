# app/services/ai/groq_client.py
import time
import requests
from fastapi import HTTPException
from app.core.config import GROQ_API_KEY, GROQ_BASE_URL, GROQ_MODEL
from .rate_limiter import groq_rate_limiter


def call_groq(messages, temperature=0.2, max_tokens=2000, retries=5):
    """
    Call Groq API with exponential backoff for rate limits
    """
    # Wait if we're about to hit rate limits
    groq_rate_limiter.wait_if_needed()
    
    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    last_error = None
    
    for attempt in range(retries):
        try:
            res = requests.post(
                f"{GROQ_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=300,
            )

            # 🚨 RATE LIMIT - Exponential backoff
            if res.status_code == 429:
                # Check if Retry-After header exists
                retry_after = res.headers.get('Retry-After')
                if retry_after:
                    wait_time = int(retry_after)
                else:
                    # Exponential backoff: 5s, 10s, 20s, 40s, 80s
                    wait_time = min(5 * (2 ** attempt), 300)
                
                print(f"⏳ Groq rate limit (429). Retry {attempt + 1}/{retries} in {wait_time}s...")
                
                if attempt < retries - 1:  # Don't sleep on last attempt
                    time.sleep(wait_time)
                    continue
                else:
                    raise HTTPException(
                        status_code=429,
                        detail=f"Groq API rate limit exceeded after {retries} retries. Please wait a few minutes and try again."
                    )

            # Check for successful response
            res.raise_for_status()
            return res.json()

        except requests.exceptions.HTTPError as e:
            last_error = e
            if res.status_code == 429:
                # Already handled above
                continue
            elif attempt < retries - 1:
                wait_time = 2 ** attempt  # 1s, 2s, 4s, 8s, 16s
                print(f"⚠️ HTTP Error {res.status_code}. Retry {attempt + 1}/{retries} in {wait_time}s...")
                time.sleep(wait_time)
                continue
            else:
                raise HTTPException(
                    status_code=res.status_code,
                    detail=f"Groq API error: {str(e)}"
                )
                
        except requests.exceptions.RequestException as e:
            last_error = e
            if attempt < retries - 1:
                wait_time = 2 ** attempt
                print(f"⚠️ Request error. Retry {attempt + 1}/{retries} in {wait_time}s...")
                time.sleep(wait_time)
                continue
            else:
                raise HTTPException(
                    status_code=500,
                    detail=f"Groq API request failed: {str(e)}"
                )

    # If we've exhausted all retries
    raise HTTPException(
        status_code=429,
        detail=f"Groq API unavailable after {retries} retries. Last error: {str(last_error)}"
    )


def ask_llm_json(system_prompt: str, user_prompt: str) -> dict:
    """
    Call Groq API with system and user prompts, return parsed JSON response
    """
    from .json_utils import safe_json_parse
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    
    response = call_groq(messages, temperature=0.1, max_tokens=3000)
    content = response['choices'][0]['message']['content']
    
    # Clean the response
    content = content.strip()
    if '```json' in content:
        content = content.split('```json')[1].split('```')[0]
    elif '```' in content:
        content = content.split('```')[1].split('```')[0]
    content = content.strip()
    
    return safe_json_parse(content)


def normalize_weights_strict(job_scores: dict) -> dict:
    required = [
        "skillsFit",
        "experienceFit",
        "projectsFit",
        "educationFit",
        "communicationFit",
    ]

    if not isinstance(job_scores, dict):
        raise HTTPException(
            status_code=400,
            detail="job.scores must be provided by the job"
        )

    weights = {}

    for key in required:
        if key not in job_scores:
            raise HTTPException(
                status_code=400,
                detail=f"Missing job.scores.{key}"
            )

        try:
            value = float(job_scores[key])
        except Exception:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid value for job.scores.{key}"
            )

        if value < 0:
            raise HTTPException(
                status_code=400,
                detail=f"job.scores.{key} must be >= 0"
            )

        weights[key] = value

    total = sum(weights.values())
    if total <= 0:
        raise HTTPException(
            status_code=400,
            detail="job.scores total must be > 0"
        )

    return {k: v / total for k, v in weights.items()}