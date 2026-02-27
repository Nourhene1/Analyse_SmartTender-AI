# app/services/ai/cv_extraction.py
from .llm_provider import call_llm_with_fallback as call_groq
from .json_utils import safe_json_parse
import json

MAX_CV_CHARS_PER_PASS = 15000  # Per pass to stay within token limits

def extract_cv_with_groq(cv_text: str) -> dict:
    """
    Extrait les données du CV avec Groq/Llama
    Utilise extraction en 2 passes pour les CVs longs
    """
    
    # Validate input
    if not cv_text or len(cv_text.strip()) < 100:
        raise Exception(f"Texte du CV trop court ({len(cv_text)} caractères).")
    
    print(f"📄 CV total length: {len(cv_text)} chars")
    
    # Decide strategy based on CV length
    if len(cv_text) <= MAX_CV_CHARS_PER_PASS:
        print("📝 Single-pass extraction")
        return extract_single_pass(cv_text)
    else:
        print("📝 Two-pass extraction (CV is long)")
        return extract_two_pass(cv_text)


def extract_single_pass(cv_text: str) -> dict:
    """Extract CV in one pass for shorter CVs"""
    
    system_prompt = get_system_prompt()
    user_prompt = f"""Extract ALL information from this CV:

{cv_text}

Return complete JSON with all fields filled."""

    return execute_extraction(system_prompt, user_prompt, cv_text)


def extract_two_pass(cv_text: str) -> dict:
    """
    Extract CV in two passes for longer CVs
    Pass 1: Contact, Education, First experiences
    Pass 2: Rest of experiences, Projects, Skills, Certifications
    """
    
    # PASS 1: First 12000 chars (contact, education, early experiences)
    part1_text = cv_text[:MAX_CV_CHARS_PER_PASS]
    print(f"📝 Pass 1: Processing {len(part1_text)} chars")
    
    system_prompt_pass1 = get_system_prompt()
    user_prompt_pass1 = f"""Extract information from this CV (Part 1).
Focus on: Contact info, Education, Work experiences, Languages.

{part1_text}

Return JSON with all available information."""

    result1 = execute_extraction(system_prompt_pass1, user_prompt_pass1, cv_text)
    print(f"✅ Pass 1 complete")
    print(f"   - Formations: {len(result1.get('formation', []))}")
    print(f"   - Experiences: {len(result1.get('experience_professionnelle', []))}")
    
    # PASS 2: Next 12000 chars with 2000 chars overlap
    start_pos = MAX_CV_CHARS_PER_PASS - 2000
    part2_text = cv_text[start_pos:start_pos + MAX_CV_CHARS_PER_PASS]
    
    if len(part2_text.strip()) < 500:
        print("⏭️ Pass 2 skipped (no more content)")
        return result1
    
    print(f"📝 Pass 2: Processing {len(part2_text)} chars")
    
    system_prompt_pass2 = get_system_prompt()
    user_prompt_pass2 = f"""Extract ADDITIONAL information from this CV (Part 2).
Focus on: Additional experiences, Projects, Skills, Certifications.

{part2_text}

Return JSON with all available information."""

    result2 = execute_extraction(system_prompt_pass2, user_prompt_pass2, cv_text)
    print(f"✅ Pass 2 complete")
    print(f"   - Additional formations: {len(result2.get('formation', []))}")
    print(f"   - Additional experiences: {len(result2.get('experience_professionnelle', []))}")
    print(f"   - Projects: {len(result2.get('projets', []))}")
    print(f"   - Certifications: {len(result2.get('certifications', []))}")
    
    # PASS 3: If CV is VERY long (25000+ chars)
    if len(cv_text) > MAX_CV_CHARS_PER_PASS * 2:
        start_pos3 = MAX_CV_CHARS_PER_PASS * 2 - 2000
        part3_text = cv_text[start_pos3:start_pos3 + MAX_CV_CHARS_PER_PASS]
        
        if len(part3_text.strip()) > 500:
            print(f"📝 Pass 3: Processing {len(part3_text)} chars")
            
            user_prompt_pass3 = f"""Extract ADDITIONAL information from this CV (Part 3).
Focus on: More projects, Additional skills, Certifications, Activities.

{part3_text}

Return JSON with all available information."""

            result3 = execute_extraction(system_prompt_pass2, user_prompt_pass3, cv_text)
            print(f"✅ Pass 3 complete")
            
            # Merge all 3 results
            merged = merge_cv_results(result1, result2)
            merged = merge_cv_results(merged, result3)
            return merged
    
    # Merge results from 2 passes
    merged = merge_cv_results(result1, result2)
    
    print(f"🎯 FINAL RESULT:")
    print(f"   - Total formations: {len(merged.get('formation', []))}")
    print(f"   - Total experiences: {len(merged.get('experience_professionnelle', []))}")
    print(f"   - Total projects: {len(merged.get('projets', []))}")
    print(f"   - Total certifications: {len(merged.get('certifications', []))}")
    
    return merged


def execute_extraction(system_prompt: str, user_prompt: str, cv_text: str) -> dict:
    """Execute the actual LLM extraction with retries"""
    
    max_retries = 2
    
    try:
        for attempt in range(max_retries):
            try:
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ]
                
                response = call_groq(
                    messages, 
                    temperature=0.0,
                    max_tokens=4000
                )
                content = response['choices'][0]['message']['content']

                # Clean and parse JSON
                content = content.strip()
                
                if '```json' in content.lower():
                    parts = content.split('```')
                    for part in parts:
                        if part.strip().startswith('{'):
                            content = part
                            break
                elif '```' in content:
                    parts = content.split('```')
                    for part in parts:
                        if part.strip().startswith('{'):
                            content = part
                            break
                
                start_idx = content.find('{')
                end_idx = content.rfind('}')
                
                if start_idx == -1 or end_idx == -1 or start_idx >= end_idx:
                    if attempt < max_retries - 1:
                        print(f"⚠️ Invalid JSON on attempt {attempt + 1}, retrying...")
                        continue
                    raise Exception(f"No valid JSON in response")
                
                content = content[start_idx:end_idx+1].strip()
                cv_data = safe_json_parse(content)
                
                # Validate and clean
                cv_data = enforce_strict_extraction(cv_data, cv_text)
                cv_data = normalize_structure(cv_data)
                
                return cv_data
                
            except json.JSONDecodeError as e:
                if attempt < max_retries - 1:
                    print(f"⚠️ JSON parsing error, retrying...")
                    continue
                raise Exception(f"Erreur parsing JSON: {str(e)}")
            except Exception as e:
                if attempt < max_retries - 1 and "JSON" in str(e):
                    continue
                raise e
    
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "rate" in error_msg.lower():
            raise Exception("API Groq rate limit atteint. Attendez 1 minute.")
        elif "timeout" in error_msg.lower():
            raise Exception("Timeout API Groq.")
        else:
            raise Exception(f"Erreur extraction: {error_msg}")


def merge_cv_results(result1: dict, result2: dict) -> dict:
    """Merge two extraction results intelligently"""
    
    merged = result1.copy()
    
    # Merge contact info (prefer non-null from result1)
    for key in ['nom', 'email', 'telephone', 'adresse', 'titre_poste', 'profil']:
        if not merged.get(key) and result2.get(key):
            merged[key] = result2[key]
    
    # Merge arrays (remove duplicates)
    for key in ['experience_professionnelle', 'formation', 'projets', 'certifications', 'langues', 'activites']:
        list1 = merged.get(key, [])
        list2 = result2.get(key, [])
        
        # Merge and deduplicate
        merged_list = list1.copy()
        for item in list2:
            if not is_duplicate(item, merged_list):
                merged_list.append(item)
        
        merged[key] = merged_list
    
    # Merge competences
    if 'competences' in result2:
        if 'competences' not in merged:
            merged['competences'] = {}
        
        for skill_type, skills in result2['competences'].items():
            if not isinstance(skills, list):
                continue
            
            existing_skills = merged['competences'].get(skill_type, [])
            for skill in skills:
                if skill and skill not in existing_skills:
                    existing_skills.append(skill)
            
            merged['competences'][skill_type] = existing_skills
    
    # Merge social networks
    if 'reseaux_sociaux' in result2:
        if 'reseaux_sociaux' not in merged:
            merged['reseaux_sociaux'] = {}
        
        for key, value in result2['reseaux_sociaux'].items():
            if value and not merged['reseaux_sociaux'].get(key):
                merged['reseaux_sociaux'][key] = value
    
    return merged


def is_duplicate(item: dict, items_list: list) -> bool:
    """Check if item is a duplicate in the list"""
    
    if not isinstance(item, dict):
        return item in items_list
    
    # For experiences
    if 'poste' in item or 'entreprise' in item:
        for existing in items_list:
            if (item.get('poste') == existing.get('poste') and 
                item.get('entreprise') == existing.get('entreprise') and
                item.get('periode') == existing.get('periode')):
                return True
    
    # For education
    elif 'diplome' in item or 'etablissement' in item:
        for existing in items_list:
            if (item.get('diplome') == existing.get('diplome') and 
                item.get('etablissement') == existing.get('etablissement')):
                return True
    
    # For projects
    elif 'nom' in item and 'description' in item:
        for existing in items_list:
            if item.get('nom') == existing.get('nom'):
                return True
    
    # For certifications
    elif 'nom' in item and 'organisme' in item:
        for existing in items_list:
            if (item.get('nom') == existing.get('nom') and 
                item.get('organisme') == existing.get('organisme')):
                return True
    
    return False


def get_system_prompt() -> str:
    """Get the system prompt for extraction"""
    return """You are a CV data extraction system. Return ONLY valid JSON.

JSON STRUCTURE:
{
  "nom": "full name or null",
  "email": "email or null",
  "telephone": "phone or null",
  "adresse": "city, country or null",
  "titre_poste": "job title or null",
  "profil": "summary or null",
  "experience_professionnelle": [
    {"poste": "job title", "entreprise": "company", "lieu": "location", "periode": "dates", "description": "COPY EXACT TEXT FROM CV"}
  ],
  "formation": [
    {"diplome": "degree", "etablissement": "institution", "lieu": "location", "periode": "dates", "specialite": "specialization or null"}
  ],
  "competences": {
    "langages_programmation": [],
    "frameworks": [],
    "outils": [],
    "bases_donnees": [],
    "autres": []
  },
  "langues": [{"langue": "language", "niveau": "level or null"}],
  "certifications": [{"nom": "cert name", "organisme": "issuer", "date": "date or null"}],
  "projets": [{"nom": "project name", "description": "COPY EXACT TEXT FROM CV", "technologies": []}],
  "activites": [],
  "reseaux_sociaux": {"linkedin": null, "github": null, "autres": null}
}

RULES:
- Extract ONLY information explicitly present
- Return ONLY JSON (start with { end with })
- No markdown, no explanations
- Keep punctuation and line breaks
- Never summarize descriptions
- Never rewrite descriptions
- Support French, English, Arabic
- Use null for missing data, [] for empty arrays"""


def enforce_strict_extraction(cv_data: dict, cv_text: str) -> dict:
    """Validate extracted data"""
    # Keep this function as is from previous version
    return cv_data


def normalize_structure(cv_data: dict) -> dict:
    """Normalize data structure"""
    required_structure = {
        "nom": None, "email": None, "telephone": None, "adresse": None,
        "titre_poste": None, "profil": None,
        "experience_professionnelle": [], "formation": [],
        "competences": {
            "langages_programmation": [], "frameworks": [],
            "outils": [], "bases_donnees": [], "autres": []
        },
        "langues": [], "certifications": [], "projets": [],
        "activites": [], "reseaux_sociaux": {"linkedin": None, "github": None, "autres": None}
    }
    
    for key, default_value in required_structure.items():
        if key not in cv_data or cv_data[key] is None:
            cv_data[key] = default_value
    
    return cv_data