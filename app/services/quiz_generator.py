# app/services/ai/quiz_generator.py
import json
import re
from .groq_service import call_groq
from .llm_provider import call_llm_with_fallback


def generate_quiz_for_job(job_data: dict, num_questions: int = 10, existing_questions: list = None) -> list:
    """
    Génère un quiz technique basé sur les données d'une offre d'emploi.
    Évite de générer des questions qui existent déjà.
    
    Args:
        job_data: {titre, description, technologies, scores}
        num_questions: nombre de questions (défaut: 10)
        existing_questions: liste de textes de questions déjà existantes à éviter
    
    Returns:
        Liste de questions avec options et réponse correcte
    """
    
    if existing_questions is None:
        existing_questions = []
    
    titre = job_data.get("titre", "")
    description = job_data.get("description", "")
    technologies = job_data.get("technologies", [])
    scores = job_data.get("scores", {})
    
    # Construire la distribution des questions selon les scores
    distribution = _build_question_distribution(scores, num_questions)
    
    tech_list = ", ".join(technologies) if technologies else "technologies mentionnées dans la description"
    
    # ✅ Construire la section des questions à éviter
    avoid_section = ""
    if existing_questions:
        avoid_list = "\n".join(f"- {q}" for q in existing_questions)
        avoid_section = f"""

⚠️ QUESTIONS DÉJÀ EXISTANTES (NE PAS RÉPÉTER NI REFORMULER):
{avoid_list}

Tu dois générer des questions COMPLÈTEMENT DIFFÉRENTES des questions ci-dessus.
Ne reformule pas ces questions. Ne pose pas de questions similaires sur le même concept.
Chaque nouvelle question doit couvrir un aspect DIFFÉRENT du sujet."""
    
    system_prompt = """Tu es un expert en recrutement technique. Tu génères des quiz techniques précis et professionnels pour évaluer les candidats.

RÈGLES STRICTES:
- Réponds UNIQUEMENT avec un tableau JSON valide, sans texte avant ou après
- Pas de backticks, pas de markdown, juste le JSON brut
- Chaque question doit avoir exactement 4 options (A, B, C, D)
- Une seule réponse correcte par question
- Les questions doivent être variées en difficulté (facile, moyen, difficile)
- Les mauvaises réponses doivent être plausibles mais clairement incorrectes
- Les questions doivent être en français
- Garde les explications COURTES (1 phrase max)
- NE JAMAIS répéter ou reformuler une question existante"""

    user_prompt = f"""Génère exactement {num_questions} questions techniques NOUVELLES et UNIQUES pour cette offre d'emploi:

POSTE: {titre}
DESCRIPTION: {description[:1500]}
TECHNOLOGIES: {tech_list}
{avoid_section}

DISTRIBUTION DES QUESTIONS:
{json.dumps(distribution, indent=2, ensure_ascii=False)}

FORMAT JSON ATTENDU (tableau de questions):
[
  {{
    "question": "Quelle est la commande pour...",
    "category": "skillsFit",
    "difficulty": "medium",
    "options": [
      {{"key": "A", "text": "Option A"}},
      {{"key": "B", "text": "Option B"}},
      {{"key": "C", "text": "Option C"}},
      {{"key": "D", "text": "Option D"}}
    ],
    "correctAnswer": "B",
    "explanation": "Explication courte"
  }}
]

CATÉGORIES: skillsFit, experienceFit, projectsFit, educationFit, communicationFit
NIVEAUX: easy, medium, hard

Génère le JSON maintenant:"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    
    # ✅ Calculer max_tokens selon le nombre de questions (~400 tokens par question)
    estimated_tokens = num_questions * 400 + 200
    max_tokens = min(max(estimated_tokens, 4000), 8000)
    
    # ✅ Retry logic (2 tentatives)
    last_error = None
    for attempt in range(2):
        try:
            response = call_llm_with_fallback(
                messages, 
                temperature=0.3, 
                max_tokens=max_tokens
            )
            content = response['choices'][0]['message']['content']
            
            # Nettoyer le contenu
            content = _clean_llm_response(content)
            
            # Tenter de parser le JSON (avec réparation si tronqué)
            questions = _safe_parse_json(content)
            
            # Valider et nettoyer
            validated = _validate_questions(questions)
            
            # ✅ Supprimer les doublons côté code (filet de sécurité)
            if existing_questions:
                validated = _remove_duplicates(validated, existing_questions)
            
            if len(validated) == 0:
                raise Exception("Aucune question valide générée")
            
            print(f"✅ Parsed {len(validated)} valid unique questions (attempt {attempt + 1})")
            return validated
            
        except Exception as e:
            last_error = e
            print(f"⚠️ Attempt {attempt + 1} failed: {e}")
            max_tokens = 8000
            continue
    
    raise Exception(f"Échec après 2 tentatives: {str(last_error)}")


def _remove_duplicates(new_questions: list, existing_questions: list) -> list:
    """
    ✅ Supprime les questions qui sont trop similaires aux questions existantes.
    Utilise une comparaison normalisée pour détecter les doublons même reformulés.
    """
    if not existing_questions:
        return new_questions
    
    # Normaliser les questions existantes
    existing_normalized = set()
    for q in existing_questions:
        existing_normalized.add(_normalize_text(q))
    
    filtered = []
    for q in new_questions:
        new_norm = _normalize_text(q["question"])
        
        # Vérifier si c'est un doublon exact (après normalisation)
        if new_norm in existing_normalized:
            print(f"🚫 Doublon exact supprimé: {q['question'][:80]}...")
            continue
        
        # Vérifier la similarité (mots en commun > 70%)
        is_similar = False
        for existing_norm in existing_normalized:
            similarity = _text_similarity(new_norm, existing_norm)
            if similarity > 0.70:
                print(f"🚫 Doublon similaire ({similarity:.0%}) supprimé: {q['question'][:80]}...")
                is_similar = True
                break
        
        if not is_similar:
            filtered.append(q)
    
    removed_count = len(new_questions) - len(filtered)
    if removed_count > 0:
        print(f"✅ {removed_count} doublon(s) supprimé(s), {len(filtered)} questions uniques conservées")
    
    return filtered


def _normalize_text(text: str) -> str:
    """Normalise le texte pour la comparaison"""
    text = text.lower().strip()
    # Supprimer la ponctuation
    text = re.sub(r'[^\w\s]', '', text)
    # Supprimer les espaces multiples
    text = re.sub(r'\s+', ' ', text)
    return text


def _text_similarity(text1: str, text2: str) -> float:
    """Calcule la similarité entre deux textes (Jaccard sur les mots)"""
    words1 = set(text1.split())
    words2 = set(text2.split())
    
    if not words1 or not words2:
        return 0.0
    
    intersection = words1 & words2
    union = words1 | words2
    
    return len(intersection) / len(union) if union else 0.0


def _clean_llm_response(content: str) -> str:
    """Nettoie la réponse du LLM pour extraire le JSON"""
    content = content.strip()
    
    if '```json' in content:
        content = content.split('```json')[1].split('```')[0]
    elif '```' in content:
        content = content.split('```')[1].split('```')[0]
    
    content = content.strip()
    
    idx = content.find('[')
    if idx > 0:
        content = content[idx:]
    
    return content


def _safe_parse_json(content: str) -> list:
    """
    Parse le JSON avec réparation du JSON tronqué.
    """
    # 1) Essai direct
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass
    
    # 2) Réparation : extraire les questions complètes
    print("⚠️ JSON tronqué détecté, tentative de réparation...")
    
    repaired_questions = []
    depth = 0
    start = None
    
    for i, char in enumerate(content):
        if char == '{':
            if depth == 0:
                start = i
            depth += 1
        elif char == '}':
            depth -= 1
            if depth == 0 and start is not None:
                block = content[start:i + 1]
                try:
                    obj = json.loads(block)
                    if isinstance(obj, dict) and "question" in obj:
                        repaired_questions.append(obj)
                except json.JSONDecodeError:
                    pass
                start = None
    
    if repaired_questions:
        print(f"✅ Réparé: {len(repaired_questions)} questions récupérées")
        return repaired_questions
    
    # 3) Dernière tentative
    for suffix in ['}]', '"}]', '"}]}]', '"}}]']:
        try:
            fixed = content.rstrip().rstrip(',') + suffix
            result = json.loads(fixed)
            if isinstance(result, list):
                return result
        except json.JSONDecodeError:
            continue
    
    raise Exception(f"Impossible de parser le JSON. Début: {content[:200]}")


def _build_question_distribution(scores: dict, total: int) -> dict:
    """
    Répartit les questions selon les poids des scores du job.
    """
    default_scores = {
        "skillsFit": 30,
        "experienceFit": 30,
        "projectsFit": 20,
        "educationFit": 10,
        "communicationFit": 10,
    }
    
    s = scores if scores and isinstance(scores, dict) else default_scores
    
    total_weight = sum(s.values()) or 100
    
    distribution = {}
    allocated = 0
    
    categories = list(s.keys())
    for i, cat in enumerate(categories):
        weight = s.get(cat, 0)
        if i == len(categories) - 1:
            count = total - allocated
        else:
            count = max(1, round((weight / total_weight) * total))
            allocated += count
        
        distribution[cat] = {
            "count": max(1, count),
            "weight_percent": round((weight / total_weight) * 100),
        }
    
    return distribution


def _validate_questions(questions: list) -> list:
    """Valide et nettoie les questions générées"""
    validated = []
    
    for i, q in enumerate(questions):
        if not isinstance(q, dict):
            continue
            
        if not q.get("question"):
            continue
        if not q.get("options") or len(q.get("options", [])) != 4:
            continue
        if not q.get("correctAnswer"):
            continue
        
        clean = {
            "order": i + 1,
            "question": str(q["question"]).strip(),
            "category": q.get("category", "skillsFit"),
            "difficulty": q.get("difficulty", "medium"),
            "options": [],
            "correctAnswer": str(q["correctAnswer"]).strip().upper(),
            "explanation": str(q.get("explanation", "")).strip(),
        }
        
        valid_keys = {"A", "B", "C", "D"}
        for opt in q["options"]:
            if isinstance(opt, dict) and opt.get("key") and opt.get("text"):
                clean["options"].append({
                    "key": str(opt["key"]).strip().upper(),
                    "text": str(opt["text"]).strip(),
                })
        
        if len(clean["options"]) != 4:
            continue
            
        if clean["correctAnswer"] not in valid_keys:
            continue
        
        if clean["difficulty"] not in ("easy", "medium", "hard"):
            clean["difficulty"] = "medium"
        
        valid_categories = {"skillsFit", "experienceFit", "projectsFit", "educationFit", "communicationFit"}
        if clean["category"] not in valid_categories:
            clean["category"] = "skillsFit"
            
        validated.append(clean)
    
    return validated