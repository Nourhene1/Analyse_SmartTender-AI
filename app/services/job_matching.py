# app/services/ai/job_matching.py
from .groq_service import call_groq, normalize_weights_strict, ask_llm_json
from .json_utils import safe_json_parse


def safe_score(v):
    try:
        v = float(v)
        return max(0.0, min(1.0, v))
    except Exception:
        return 0.0


# ── poids par défaut (utilisés quand aucun score personnalisé) ──────────
DEFAULT_WEIGHTS = {
    "skillsFit":       0.35,
    "experienceFit":   0.25,
    "projectsFit":     0.20,
    "educationFit":    0.10,
    "communicationFit":0.10,
}

def _safe_weights(job_scores):
    """
    ✅ FIX BUG 1: normalize_weights_strict(None) crashait.
    Si pas de scores → retourner les poids par défaut.
    """
    if not job_scores or not isinstance(job_scores, dict):
        return DEFAULT_WEIGHTS
    # Vérifier que les valeurs sont non-nulles
    vals = [v for v in job_scores.values() if v is not None and v != 0]
    if not vals:
        return DEFAULT_WEIGHTS
    try:
        result = normalize_weights_strict(job_scores)
        required = {"skillsFit", "experienceFit", "projectsFit", "educationFit", "communicationFit"}
        if required.issubset(result.keys()):
            return result
    except Exception as e:
        print(f"⚠️  normalize_weights_strict failed: {e} — using defaults")
    return DEFAULT_WEIGHTS

# =========================================================
def analyze_job_match(cv_text: str, job: dict) -> dict:
    # ================= VALIDATION =================
    job_scores = job.get("scores")
    weights = _safe_weights(job_scores)  # ✅ FIX: plus de crash si scores=None

    # ================= BUILD SKILLS TEXT =================
    hard_skills = job.get("hardSkills", [])
    soft_skills = job.get("softSkills", [])

    hard_skills_text = ", ".join(hard_skills) if hard_skills else "Non spécifiées"
    soft_skills_text = ", ".join(soft_skills) if soft_skills else "Non spécifiées"

    # ================= SYSTEM PROMPT =================
    system_prompt = """
You are a senior recruiter assistant.

Evaluate how well a candidate matches a job offer.

CRITERIA:
1) Skills Fit (hard skills + soft skills combined)
2) Professional Experience Fit
3) Projects Fit & Impact
4) Education / Certifications
5) Communication / Clarity

IMPORTANT RULES:
- Do NOT calculate any final score
- Do NOT use weights or percentages
- Return ONLY valid JSON
- Be realistic and professional
- For experience: extract EACH position with real duration, company name, and contract type
- Estimate duration from dates (e.g. "Jan 2022 - Mar 2024" = "2 ans 2 mois")
- If dates are missing, estimate from context clues
- seniorityLevel must reflect total relevant years: 0-1=junior, 1-3=mid, 3-6=senior, 6+=lead

JSON FORMAT:
{
  "detailedScores": {
    "skillsFitScore": number 0..1,
    "experienceFitScore": number 0..1,
    "projectFitScore": number 0..1,
    "educationScore": number 0..1,
    "communicationScore": number 0..1
  },

  "experienceAnalysis": {
    "totalYears": number,
    "relevantYears": number,
    "seniorityLevel": "junior|mid|senior|lead",
    "breakdown": [
      {
        "role": "string",
        "company": "string",
        "duration": "string (ex: 2 ans 3 mois)",
        "type": "freelance|cdi|cdd|stage|alternance|other",
        "relevant": true
      }
    ]
  },

  "skillsAnalysis": {
    "matchedHardSkills": [string],
    "matchedSoftSkills": [string],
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

HARD SKILLS REQUIRED:
{hard_skills_text}

SOFT SKILLS REQUIRED:
{soft_skills_text}

CV TEXT:
{cv_text[:9000]}
"""

    # ================= LLM CALL =================
    result = ask_llm_json(system_prompt, user_prompt)

    if not isinstance(result, dict):
        raise ValueError("Invalid LLM response")

    detailed = result.get("detailedScores")
    if not isinstance(detailed, dict):
        raise ValueError("LLM response missing detailedScores")

    # ================= SAFE SCORES =================
    skills = safe_score(detailed.get("skillsFitScore"))
    exp    = safe_score(detailed.get("experienceFitScore"))
    proj   = safe_score(detailed.get("projectFitScore"))
    edu    = safe_score(detailed.get("educationScore"))
    comm   = safe_score(detailed.get("communicationScore"))

    # ================= FINAL SCORE =================
    final_score = (
        skills * weights["skillsFit"]
        + exp   * weights["experienceFit"]
        + proj  * weights["projectsFit"]
        + edu   * weights["educationFit"]
        + comm  * weights["communicationFit"]
    )

    final_score = round(max(0.0, min(1.0, final_score)), 3)

    # ================= RECOMMENDATION =================
    if final_score >= 0.75:
        recommendation = "strong_hire"
    elif final_score >= 0.6:
        recommendation = "hire"
    elif final_score >= 0.4:
        recommendation = "consider"
    else:
        recommendation = "reject"

    # ================= NORMALIZE EXPERIENCE ANALYSIS =================
    experience_analysis = result.get("experienceAnalysis", {})

    # Sécurité : valeurs par défaut si LLM ne les retourne pas
    if not isinstance(experience_analysis, dict):
        experience_analysis = {}

    experience_analysis.setdefault("totalYears", 0)
    experience_analysis.setdefault("relevantYears", 0)
    experience_analysis.setdefault("seniorityLevel", "junior")
    experience_analysis.setdefault("breakdown", [])

    # ================= FINAL RESPONSE =================
    return {
        "status": "DONE",
        "score": final_score,
        "recommendation": result.get("recommendation", recommendation),

        "detailedScores": detailed,

        "experienceAnalysis": experience_analysis,

        "summary":    result.get("summary"),
        "strengths":  result.get("strengths", []),
        "weaknesses": result.get("weaknesses", []),

        "skillsAnalysis": result.get("skillsAnalysis", {}),
        "riskMitigation": result.get("riskMitigation", {}),
        "nextSteps":      result.get("nextSteps", {}),
    }