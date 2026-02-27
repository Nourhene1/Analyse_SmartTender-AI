# app/services/document_service.py
import io
import os
from datetime import datetime
from docx import Document
from docx.shared import Pt, RGBColor, Cm, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
# ⚠️ Choisir selon ta structure :
# Option A — si tu as app/services/ai/groq_client.py
from app.services.groq_service import ask_llm_json
# Option B — si tu as app/services/groq_service.py
# from app.services.groq_service import ask_llm_json


# ── Couleurs entreprise ───────────────────────────────────────
GREEN      = RGBColor(0x4E, 0x8F, 0x2F)
DARK_GREEN = RGBColor(0x1A, 0x2F, 0x1A)
GRAY       = RGBColor(0x6B, 0x72, 0x80)
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)


def generate_response_document(tender_data: dict, candidates: list, company_info: dict) -> bytes:
    """
    Module 3 — Génère un dossier de réponse complet (Word .docx)
    tender_data : résultat de analyze_tender()
    candidates  : liste de profils candidats matchés
    company_info: infos de l'entreprise
    """
    # ── 1. Générer le contenu avec le LLM ────────────────────
    generated = _generate_content_with_llm(tender_data, candidates, company_info)

    # ── 2. Construire le document Word ────────────────────────
    doc = Document()
    _setup_page(doc)

    # Page de garde
    _add_cover_page(doc, tender_data, company_info)
    doc.add_page_break()

    # Sommaire
    _add_section(doc, "SOMMAIRE", "")
    items = [
        "1. Présentation de l'entreprise",
        "2. Compréhension du besoin",
        "3. Notre approche méthodologique",
        "4. Profils proposés",
        "5. Planning prévisionnel",
        "6. Conclusion"
    ]
    for item in items:
        p = doc.add_paragraph(item)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
    doc.add_page_break()

    # 1. Présentation entreprise
    _add_section(doc, "1. PRÉSENTATION DE L'ENTREPRISE", generated.get("presentation_entreprise", ""))
    doc.add_paragraph()

    # 2. Compréhension du besoin
    _add_section(doc, "2. COMPRÉHENSION DU BESOIN", generated.get("comprehension_besoin", ""))

    # Tableau des requirements
    reqs = tender_data.get("requirements", {})
    all_reqs = (
        reqs.get("technical", []) +
        reqs.get("functional", []) +
        reqs.get("experience", [])
    )
    if all_reqs:
        _add_subsection(doc, "Exigences identifiées")
        _add_requirements_table(doc, all_reqs)
    doc.add_paragraph()

    # 3. Approche méthodologique
    _add_section(doc, "3. NOTRE APPROCHE MÉTHODOLOGIQUE", generated.get("approche_methodologique", ""))
    doc.add_paragraph()

    # 4. Profils proposés
    _add_section(doc, "4. PROFILS PROPOSÉS", "")
    for i, candidate in enumerate(candidates, 1):
        _add_candidate_profile(doc, candidate, i)
    doc.add_paragraph()

    # 5. Planning
    _add_section(doc, "5. PLANNING PRÉVISIONNEL", generated.get("planning", ""))
    doc.add_paragraph()

    # 6. Conclusion
    _add_section(doc, "6. CONCLUSION", generated.get("conclusion", ""))

    # Footer final
    _add_footer_text(doc, company_info)

    # ── 3. Sauvegarder en bytes ───────────────────────────────
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


def generate_candidate_profile(candidate: dict, tender_data: dict) -> bytes:
    """
    Génère une fiche profil candidat formatée (Word)
    """
    generated = _generate_profile_content(candidate, tender_data)

    doc = Document()
    _setup_page(doc)

    # En-tête profil
    _add_profile_header(doc, candidate)
    doc.add_paragraph()

    # Résumé
    _add_section(doc, "PROFIL SYNTHÉTIQUE", generated.get("resume_profil", ""))
    doc.add_paragraph()

    # Compétences techniques
    skills = candidate.get("skills", []) or candidate.get("hardSkills", [])
    if skills:
        _add_section(doc, "COMPÉTENCES TECHNIQUES", "")
        _add_skills_table(doc, skills)
    doc.add_paragraph()

    # Expériences
    experiences = candidate.get("experiences", [])
    if experiences:
        _add_section(doc, "EXPÉRIENCES PROFESSIONNELLES", "")
        for exp in experiences[:4]:
            _add_experience_block(doc, exp)
    doc.add_paragraph()

    # Adéquation avec le poste
    _add_section(doc, "ADÉQUATION AVEC LE POSTE", generated.get("adequation", ""))

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


# ── Helpers LLM ──────────────────────────────────────────────

def _generate_content_with_llm(tender_data, candidates, company_info):
    system_prompt = """Tu es un expert en rédaction de réponses aux appels d'offres.
Génère du contenu professionnel en français pour un dossier de réponse.
Retourne UNIQUEMENT un JSON valide avec ces clés :
{
  "presentation_entreprise": "texte 2-3 paragraphes",
  "comprehension_besoin": "texte 2-3 paragraphes",
  "approche_methodologique": "texte 2-3 paragraphes",
  "planning": "texte décrivant le planning en 3-4 phases",
  "conclusion": "texte 1-2 paragraphes de conclusion engageante"
}"""

    names = [c.get("fullName") or f"{c.get('prenom','')} {c.get('nom','')}".strip() for c in candidates[:3]]
    user_prompt = f"""Tender: {tender_data.get('titre', 'Appel d offres')}
Organisation: {tender_data.get('organisation', '')}
Requirements: {tender_data.get('requirements', {})}
Keywords: {tender_data.get('keywords', [])}
Entreprise: {company_info.get('name', 'SmartTender ESN')}
Candidats proposés: {names}"""

    try:
        return ask_llm_json(system_prompt, user_prompt)
    except Exception:
        return {
            "presentation_entreprise": f"{company_info.get('name', 'Notre entreprise')} est une ESN spécialisée en solutions digitales innovantes. Forte de plusieurs années d'expérience, nous accompagnons nos clients dans leurs transformations numériques.",
            "comprehension_besoin": f"Nous avons analysé votre appel d'offres concernant : {tender_data.get('titre', '')}. Notre équipe a identifié les enjeux clés et les exigences techniques.",
            "approche_methodologique": "Notre approche agile garantit une livraison itérative et transparente. Nous proposons un cadre méthodologique éprouvé basé sur Scrum.",
            "planning": "Phase 1 (S1-S2) : Cadrage et analyse\nPhase 2 (S3-S6) : Développement\nPhase 3 (S7-S8) : Tests et recette\nPhase 4 (S9) : Déploiement",
            "conclusion": "Convaincus d'être le partenaire idéal pour ce projet, nous restons disponibles pour tout complément d'information."
        }


def _generate_profile_content(candidate, tender_data):
    name = candidate.get("fullName") or f"{candidate.get('prenom','')} {candidate.get('nom','')}".strip()
    system_prompt = """Génère du contenu pour une fiche profil candidat.
Retourne UNIQUEMENT un JSON :
{
  "resume_profil": "résumé professionnel en 2 paragraphes",
  "adequation": "explication de l'adéquation du profil avec le poste en 2 paragraphes"
}"""

    user_prompt = f"""Candidat: {name}
Score match: {candidate.get('matchScore', candidate.get('score', 'N/A'))}%
Skills: {candidate.get('skills', candidate.get('hardSkills', []))}
Tender: {tender_data.get('titre', '')}
Requirements: {tender_data.get('competences_requises', [])}"""

    try:
        return ask_llm_json(system_prompt, user_prompt)
    except Exception:
        return {
            "resume_profil": f"{name} est un profil expérimenté correspondant aux exigences du poste.",
            "adequation": f"Le profil présente une excellente adéquation avec les requirements techniques identifiés dans l'appel d'offres."
        }


# ── Helpers Word ─────────────────────────────────────────────

def _setup_page(doc):
    for section in doc.sections:
        section.page_width  = Cm(21)
        section.page_height = Cm(29.7)
        section.left_margin   = Cm(2.5)
        section.right_margin  = Cm(2.5)
        section.top_margin    = Cm(2)
        section.bottom_margin = Cm(2)


def _add_cover_page(doc, tender_data, company_info):
    # Titre entreprise
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(company_info.get("name", "SmartTender AI").upper())
    run.font.size = Pt(22)
    run.font.bold = True
    run.font.color.rgb = GREEN

    doc.add_paragraph()
    doc.add_paragraph()

    # Titre document
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("DOSSIER DE RÉPONSE")
    run.font.size = Pt(28)
    run.font.bold = True
    run.font.color.rgb = DARK_GREEN

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("APPEL D'OFFRES")
    run.font.size = Pt(18)
    run.font.color.rgb = GRAY

    doc.add_paragraph()
    doc.add_paragraph()

    # Titre du tender
    titre = tender_data.get("titre", "Appel d'offres")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(titre)
    run.font.size = Pt(16)
    run.font.bold = True

    doc.add_paragraph()

    # Infos
    org = tender_data.get("organisation", "")
    if org:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(f"Émis par : {org}")
        run.font.size = Pt(12)
        run.font.color.rgb = GRAY

    deadline = tender_data.get("deadline")
    if deadline:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(f"Date limite : {deadline}")
        run.font.size = Pt(12)
        run.font.color.rgb = GRAY

    doc.add_paragraph()
    doc.add_paragraph()
    doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(f"Document généré le {datetime.now().strftime('%d/%m/%Y')}")
    run.font.size = Pt(10)
    run.font.color.rgb = GRAY


def _add_section(doc, title, content):
    p = doc.add_paragraph()
    run = p.add_run(title)
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.color.rgb = DARK_GREEN
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)

    # Ligne verte sous le titre
    p_line = doc.add_paragraph()
    run_line = p_line.add_run("─" * 80)
    run_line.font.size = Pt(6)
    run_line.font.color.rgb = GREEN
    p_line.paragraph_format.space_after = Pt(6)

    if content:
        p_content = doc.add_paragraph(content)
        p_content.paragraph_format.space_before = Pt(4)


def _add_subsection(doc, title):
    p = doc.add_paragraph()
    run = p.add_run(title)
    run.font.size = Pt(11)
    run.font.bold = True
    run.font.color.rgb = GREEN
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)


def _add_requirements_table(doc, requirements):
    if not requirements:
        return
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"

    # Header
    hdr = table.rows[0].cells
    for cell, text in zip(hdr, ["#", "Exigence identifiée"]):
        cell.text = text
        for run in cell.paragraphs[0].runs:
            run.font.bold = True
            run.font.color.rgb = WHITE
        cell._tc.get_or_add_tcPr()

    for i, req in enumerate(requirements, 1):
        row = table.add_row().cells
        row[0].text = str(i)
        row[1].text = req


def _add_candidate_profile(doc, candidate, index):
    name = candidate.get("fullName") or f"{candidate.get('prenom','')} {candidate.get('nom','')}".strip() or "Candidat"
    score = candidate.get("matchScore", candidate.get("score", "N/A"))

    _add_subsection(doc, f"Profil {index} — {name}")

    # Score badge
    p = doc.add_paragraph()
    run = p.add_run(f"✦ Match Score : {score}%   |   ")
    run.font.bold = True
    run.font.color.rgb = GREEN

    job = candidate.get("jobTitle", "")
    if job:
        run2 = p.add_run(f"Poste : {job}")
        run2.font.color.rgb = GRAY

    # Skills
    skills = candidate.get("skills") or candidate.get("hardSkills") or []
    if skills:
        p2 = doc.add_paragraph()
        run3 = p2.add_run("Compétences : ")
        run3.font.bold = True
        p2.add_run(", ".join(skills[:8]))

    doc.add_paragraph()


def _add_profile_header(doc, candidate):
    name = candidate.get("fullName") or f"{candidate.get('prenom','')} {candidate.get('nom','')}".strip()
    p = doc.add_paragraph()
    run = p.add_run(name.upper())
    run.font.size = Pt(20)
    run.font.bold = True
    run.font.color.rgb = DARK_GREEN

    email = candidate.get("email", "")
    if email:
        p2 = doc.add_paragraph(email)
        for run in p2.runs:
            run.font.color.rgb = GRAY


def _add_skills_table(doc, skills):
    cols = 3
    rows = (len(skills) + cols - 1) // cols
    table = doc.add_table(rows=rows, cols=cols)
    flat = list(skills) + [""] * (rows * cols - len(skills))
    for i, skill in enumerate(flat):
        table.rows[i // cols].cells[i % cols].text = f"✓  {skill}" if skill else ""


def _add_experience_block(doc, exp):
    title = exp.get("title") or exp.get("poste", "")
    company = exp.get("company") or exp.get("entreprise", "")
    period = exp.get("period") or exp.get("periode", "")

    if title:
        p = doc.add_paragraph()
        run = p.add_run(f"{title}")
        run.font.bold = True
        run.font.size = Pt(11)

        if company or period:
            detail = " | ".join(filter(None, [company, period]))
            run2 = p.add_run(f"  —  {detail}")
            run2.font.color.rgb = GRAY
            run2.font.size = Pt(10)


def _add_footer_text(doc, company_info):
    doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run(f"— {company_info.get('name', 'SmartTender ESN')} — Document confidentiel — {datetime.now().year} —")
    run.font.size = Pt(9)
    run.font.color.rgb = GRAY
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER