# app/services/groq_service.py

import json
import requests
from app.core.config import GROQ_API_KEY, GROQ_BASE_URL, GROQ_MODEL
import os
import json
import time 
from groq import Groq
from fastapi import HTTPException
from fastapi import HTTPException
import requests
import time
from fastapi import HTTPException
import json

def safe_json_parse(text: str) -> dict:
    """
    Extrait le premier JSON valide d'un texte LLM
    """
    text = text.strip()

    # cas ```json
    if "```" in text:
        text = text.replace("```json", "").replace("```", "").strip()

    first_brace = text.find("{")
    last_brace = text.rfind("}")

    if first_brace == -1 or last_brace == -1:
        raise Exception("No JSON object found in LLM response")

    json_str = text[first_brace:last_brace + 1]
    return json.loads(json_str)


def call_groq(messages, temperature=0.2, max_tokens=2000, retries=3):
    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    for i in range(retries):
        try:
            response = requests.post(
                f"{GROQ_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=120,
            )

            if response.status_code == 429:
                wait = 5 + i * 5
                print(f"⏳ Rate limit – attente {wait}s")
                time.sleep(wait)
                continue

            response.raise_for_status()
            return response.json()

        except Exception as e:
            if i == retries - 1:
                raise HTTPException(status_code=500, detail=str(e))
            time.sleep(2)

MAX_CV_CHARS = 6000       # ⬅️ limit important
MAX_TOKENS = 1800        # ⬅️ anti rate-limit
RETRIES = 5              # ⬅️ retry Groq

#sprint1
def extract_cv_with_groq(cv_text: str) -> dict:
    safe_cv_text = cv_text[:MAX_CV_CHARS]
    """Extrait les données du CV avec Groq/Llama"""

    system_prompt = """Tu es un expert en extraction de données de CV. Tu dois extraire TOUTES les informations de manière détaillée.

Analyse le CV et extrait les informations au format JSON strict:
{
  "nom": "prénom et nom complet",
  "email": "adresse@email.com",
  "telephone": "+216...",
  "adresse": "ville, pays",
  "titre_poste": "titre professionnel recherché",
  "profil": "résumé du profil en 1-2 phrases",
  "experience_professionnelle": [
    {
      "poste": "titre du poste",
      "entreprise": "nom de l'entreprise",
      "lieu": "ville, pays",
      "periode": "dates début - fin",
      "description": "description complète des responsabilités et réalisations"
    }
  ],
  "formation": [
    {
      "diplome": "nom du diplôme",
      "etablissement": "nom de l'établissement",
      "lieu": "ville",
      "periode": "dates",
      "specialite": "spécialité si mentionnée"
    }
  ],
  "competences": {
    "langages_programmation": ["langage1", "langage2"],
    "frameworks": ["framework1", "framework2"],
    "outils": ["outil1", "outil2"],
    "bases_donnees": ["db1", "db2"],
    "autres": ["autre1", "autre2"]
  },
  "langues": [
    {
      "langue": "nom de la langue",
      "niveau": "niveau si mentionné"
    }
  ],
  "certifications": [
    {
      "nom": "nom de la certification",
      "organisme": "organisme délivreur",
      "date": "date si mentionnée"
    }
  ],
  "projets": [
    {
      "nom": "nom du projet",
      "description": "description du projet",
      "technologies": ["tech1", "tech2"]
    }
  ],
  "activites": ["activité1", "activité2"],
  "reseaux_sociaux": {
    "linkedin": "url si présent",
    "github": "url si présent",
    "autres": "autres liens"
  }
}

IMPORTANT: 
- Extrait TOUTES les informations disponibles
- Sois le plus détaillé possible
- Si une information manque, mets null ou []
- Réponds UNIQUEMENT avec du JSON valide, sans texte avant ou après
RÈGLES STRICTES ANTI-HALLUCINATION :
- N'invente JAMAIS d'informations.
- Toute valeur doit être explicitement présente dans le CV.
- Si l'information n'existe pas dans le CV, retourne null (ou []).
- Ne déduis rien (âge, ville, diplôme, dates, etc.). Zéro hypothèses.
- Si tu n'es pas sûr à 100%, mets null.
- Réponds uniquement avec JSON valide.

INTERDICTION ABSOLUE :
- Si une valeur n'est PAS copiée textuellement du CV, retourne null.
- N'utilise JAMAIS d'exemples génériques (John Doe, ABC Company, New York, etc.).
- Toute valeur doit apparaître EXACTEMENT dans le texte fourni.

"""


    user_prompt = f"""Voici le CV complet à analyser:

{cv_text}

Extrait TOUTES les informations au format JSON détaillé."""

    try:
        response = requests.post(
            f"{GROQ_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.1,
                "max_tokens": 3000
            },
            timeout=120
        )

        response.raise_for_status()
        content = response.json()['choices'][0]['message']['content']

        # Nettoyer la réponse
        content = content.strip()
        if '```json' in content:
            content = content.split('```json')[1].split('```')[0]
        elif '```' in content:
            content = content.split('```')[1].split('```')[0]
        content = content.strip()

        # Parser le JSON
        cv_data = safe_json_parse(content)
        cv_data = enforce_strict_extraction(cv_data, cv_text)
        return cv_data


    except requests.exceptions.RequestException as e:
        raise Exception(f"Erreur API Groq: {str(e)}")
    except json.JSONDecodeError as e:
        raise Exception(f"Erreur parsing JSON: {str(e)}")
    except Exception as e:
        raise Exception(f"Erreur inattendue: {str(e)}")

def enforce_strict_extraction(cv_data: dict, cv_text: str) -> dict:
    text = cv_text.lower()

    def clean(value):
        if not value:
            return None
        return value.strip()

    def exists(value):
        if not value:
            return False
        return value.lower() in text

    # champs CRITIQUES (لازم تطابق حرفي)
    for field in ["nom", "email", "telephone"]:
        if not exists(cv_data.get(field)):
            cv_data[field] = None

    # adresse: city فقط
    if cv_data.get("adresse") and not exists(cv_data["adresse"]):
        cv_data["adresse"] = None

    # experiences
    for exp in cv_data.get("experience_professionnelle", []):
        if not exists(exp.get("entreprise")):
            exp["entreprise"] = None
        if not exists(exp.get("lieu")):
            exp["lieu"] = None

    # formation
    for f in cv_data.get("formation", []):
        if not exists(f.get("etablissement")):
            f["etablissement"] = None
        if not exists(f.get("lieu")):
            f["lieu"] = None

    # langues
    cv_data["langues"] = [
        l for l in cv_data.get("langues", [])
        if exists(l.get("langue"))
    ]

    return cv_data

#sprint 2

client = Groq(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1"
)
MODEL_NAME = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
from typing import Dict, Any, List

def safe_json_parse(text: str) -> dict:
    text = text.strip()

    if "```" in text:
        text = text.replace("```json", "").replace("```", "").strip()

    first_brace = text.find("{")
    last_brace = text.rfind("}")

    if first_brace == -1 or last_brace == -1:
        raise Exception("No JSON object found in LLM response")

    json_str = text[first_brace:last_brace + 1]
    return json.loads(json_str)



def analyze_ai_generated(cv_text: str) -> dict:
    """
    Analyse 1:
    هل الـ CV AI-generated ولا لا؟
    يرجّع:
    {
      "isAIGenerated": true/false,
      "confidence": 0..1,
      "explanation": "..."
    }
    """
    system_prompt = """
You are an AI assistant that detects whether a CV/resume text is likely AI-generated.
Return ONLY valid JSON. No markdown. No backticks.
JSON format:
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

    # validation بسيطة
    if "isAIGenerated" not in result or "confidence" not in result:
        raise HTTPException(status_code=500, detail="Invalid AI detection JSON schema")

    return result



def ask_llm_json(system_prompt: str, user_prompt: str) -> dict:
    messages = [
        {
            "role": "system",
            "content": (
                system_prompt
                + "\n\nIMPORTANT:\n"
                "- Réponds UNIQUEMENT avec du JSON valide\n"
                "- Pas de ```\n"
                "- Pas de texte hors JSON\n"
            )
        },
        {"role": "user", "content": user_prompt},
    ]

    result = call_groq(messages)

    content = result["choices"][0]["message"]["content"].strip()

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail=f"❌ JSON invalide retourné par le LLM:\n{content[:300]}"
        )

# =========================================================
# AI Detection
# =========================================================

def analyze_ai_generated(cv_text: str) -> dict:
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


# =========================================================
# Job Match helpers
# =========================================================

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


def safe_score(v):
    try:
        v = float(v)
        return max(0.0, min(1.0, v))
    except Exception:
        return 0.0


# =========================================================
# MAIN Job Match

# =========================================================
# MAIN Job Match (FINAL – FRONT COMPATIBLE)
# =========================================================
def analyze_job_match(cv_text: str, job: dict) -> dict:
    # ================= VALIDATION =================
    job_scores = job.get("scores")
    weights = normalize_weights_strict(job_scores)

    # ================= SYSTEM PROMPT =================
    system_prompt = """
You are a senior recruiter assistant.

Evaluate how well a candidate matches a job offer.

CRITERIA:
1) Skills Fit
2) Professional Experience Fit
3) Projects Fit & Impact
4) Education / Certifications
5) Communication / Clarity

IMPORTANT RULES:
- Do NOT calculate any final score
- Do NOT use weights or percentages
- Return ONLY valid JSON
- Be realistic and professional

JSON FORMAT:
{
  "detailedScores": {
    "skillsFitScore": number 0..1,
    "experienceFitScore": number 0..1,
    "projectFitScore": number 0..1,
    "educationScore": number 0..1,
    "communicationScore": number 0..1
  },

  "skillsAnalysis": {
    "matchedSkills": [string],
    "missingMustHaveSkills": [string],
    "missingNiceToHaveSkills": [string],
    "transferableSkills": [string]
  },

  "summary": "2-3 sentence summary",

  "strengths": [string],
  "weaknesses": [string],

  "riskMitigation": {
    "riskLevel": "low|medium|high",
    "probabilityOfSuccess": "low|medium|high",
    "mitigationStrategies": [string]
  },

  "nextSteps": {
    "immediateAction": "Interview|Technical Test|Hold|Reject",
    "talentPoolStatus": "Shortlist|Backup|Rejected"
  }
}

STRICT:
- No markdown
- No backticks
- No explanations outside JSON
"""

    # ================= USER PROMPT =================
    user_prompt = f"""
JOB TITLE:
{job.get("titre")}

JOB DESCRIPTION:
{job.get("description")}

JOB TECHNOLOGIES:
{", ".join(job.get("technologies", []))}

CV TEXT:
{cv_text[:9000]}
"""

    # ================= LLM CALL =================
    result = ask_llm_json(system_prompt, user_prompt)

    if not isinstance(result, dict):
        raise HTTPException(status_code=500, detail="Invalid LLM response")

    detailed = result.get("detailedScores")
    if not isinstance(detailed, dict):
        raise HTTPException(
            status_code=500,
            detail="LLM response missing detailedScores"
        )

    # ================= SAFE SCORES =================
    skills = safe_score(detailed.get("skillsFitScore"))
    exp = safe_score(detailed.get("experienceFitScore"))
    proj = safe_score(detailed.get("projectFitScore"))
    edu = safe_score(detailed.get("educationScore"))
    comm = safe_score(detailed.get("communicationScore"))

    # ================= FINAL SCORE =================
    final_score = (
        skills * weights["skillsFit"]
        + exp * weights["experienceFit"]
        + proj * weights["projectsFit"]
        + edu * weights["educationFit"]
        + comm * weights["communicationFit"]
    )

    final_score = round(max(0.0, min(1.0, final_score)), 3)

    # ================= RECOMMENDATION (SECURITY) =================
    if final_score >= 0.75:
        recommendation = "strong_hire"
    elif final_score >= 0.6:
        recommendation = "hire"
    elif final_score >= 0.4:
        recommendation = "consider"
    else:
        recommendation = "reject"

    # ================= FINAL RESPONSE =================
    return {
        "status": "DONE",
        "score": final_score,
        "recommendation": result.get("recommendation", recommendation),

        "detailedScores": detailed,

        "summary": result.get("summary"),
        "strengths": result.get("strengths", []),
        "weaknesses": result.get("weaknesses", []),

        "skillsAnalysis": result.get("skillsAnalysis", {}),
        "riskMitigation": result.get("riskMitigation", {}),
        "nextSteps": result.get("nextSteps", {}),
    }
