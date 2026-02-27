# app/services/tender_service.py
import re
from app.services.pdf_service import extract_text_from_pdf, clean_extracted_text

# ⚠️ Choisir selon ta structure :
# Option A — si tu as app/services/ai/groq_client.py
from app.services.groq_service import ask_llm_json
# Option B — si tu as app/services/groq_service.py
# from app.services.groq_service import ask_llm_json


def analyze_tender(pdf_bytes: bytes) -> dict:
    """
    Module 1 — Smart Tender Detection
    Extrait et analyse un appel d'offres PDF avec Groq LLM
    """
    # ── 1. Extraire le texte du PDF ──────────────────────────
    raw_text = extract_text_from_pdf(pdf_bytes)
    text = clean_extracted_text(raw_text)

    if not text or len(text.strip()) < 30:
        return {
            "success": False,
            "error": "Impossible d'extraire le texte du PDF",
            "raw_text": ""
        }

    # ── 2. Appel Groq LLM pour extraction structurée ─────────
    system_prompt = """Tu es un expert en analyse d'appels d'offres.
Analyse le document fourni et retourne UNIQUEMENT un JSON valide (sans markdown) avec cette structure exacte :
{
  "titre": "titre de l'appel d'offres",
  "organisation": "nom de l'organisation émettrice",
  "deadline": "date limite (format DD/MM/YYYY ou null)",
  "budget": "budget estimé ou null",
  "resume": "résumé en 2-3 phrases",
  "keywords": ["mot1", "mot2", ...],
  "requirements": {
    "technical": ["req1", "req2", ...],
    "functional": ["req1", "req2", ...],
    "experience": ["req1", "req2", ...]
  },
  "competences_requises": ["comp1", "comp2", ...],
  "secteur": "secteur d'activité",
  "type_marche": "fournitures|services|travaux|autre",
  "score_pertinence": 85,
  "score_justification": "explication du score"
}
Le score_pertinence (0-100) mesure si c'est un appel d'offres IT/tech pertinent pour une ESN."""

    user_prompt = f"""Voici le contenu de l'appel d'offres à analyser :

{text[:4000]}"""

    try:
        result = ask_llm_json(system_prompt, user_prompt)
    except Exception as e:
        print(f"⚠️ LLM error: {e}")
        result = _fallback_extraction(text)

    result["success"] = True
    result["raw_text"] = text[:500] + "..." if len(text) > 500 else text
    result["char_count"] = len(text)

    return result


def _fallback_extraction(text: str) -> dict:
    """
    Extraction basique par règles si le LLM échoue
    """
    keywords = _extract_keywords_regex(text)
    return {
        "titre": _extract_title(text),
        "organisation": "",
        "deadline": None,
        "budget": None,
        "resume": text[:200] + "..." if len(text) > 200 else text,
        "keywords": keywords,
        "requirements": {
            "technical": keywords[:5],
            "functional": [],
            "experience": []
        },
        "competences_requises": keywords,
        "secteur": "Non déterminé",
        "type_marche": "services",
        "score_pertinence": 50,
        "score_justification": "Analyse basique (LLM indisponible)"
    }


def _extract_title(text: str) -> str:
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    for line in lines[:10]:
        if len(line) > 10 and len(line) < 150:
            return line
    return "Appel d'offres"


def _extract_keywords_regex(text: str) -> list:
    TECH_KEYWORDS = [
        "python", "java", "javascript", "react", "angular", "node",
        "fastapi", "django", "docker", "kubernetes", "aws", "azure",
        "sql", "mongodb", "postgresql", "api", "rest", "microservices",
        "agile", "scrum", "devops", "ci/cd", "machine learning", "ia",
        "cloud", "sécurité", "cybersécurité", "data", "analyse",
        "développement", "web", "mobile", "backend", "frontend"
    ]
    text_lower = text.lower()
    found = [kw for kw in TECH_KEYWORDS if kw in text_lower]
    return list(set(found))[:15]


def score_tender_vs_company(tender_data: dict, company_profile: dict) -> dict:
    """
    Calcule un score de pertinence tender vs profil entreprise
    """
    system_prompt = """Tu es un expert en réponse aux appels d'offres.
Évalue la pertinence d'un appel d'offres pour une entreprise donnée.
Retourne UNIQUEMENT un JSON valide :
{
  "score_global": 78,
  "score_technique": 85,
  "score_experience": 70,
  "recommandation": "REPONDRE|EVALUER|PASSER",
  "points_forts": ["point1", "point2"],
  "points_faibles": ["point1"],
  "justification": "explication détaillée"
}"""

    user_prompt = f"""Appel d'offres :
{tender_data}

Profil entreprise :
{company_profile}"""

    try:
        return ask_llm_json(system_prompt, user_prompt)
    except Exception:
        return {
            "score_global": tender_data.get("score_pertinence", 50),
            "score_technique": 50,
            "score_experience": 50,
            "recommandation": "EVALUER",
            "points_forts": tender_data.get("competences_requises", [])[:3],
            "points_faibles": [],
            "justification": "Analyse automatique"
        }