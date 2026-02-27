# app/tasks/cv_tasks.py
from app.storage.jobs_store import JOBS
from app.services.pdf_service import extract_text_from_pdf
from app.services.cv_extraction import extract_cv_with_groq

def process(job_id: str, pdf_bytes: bytes):
    """
    Fonction de traitement en arrière-plan
    Extrait le texte du PDF puis utilise Groq pour extraire les données
    """
    try:
        # Mise à jour du statut
        JOBS[job_id]["status"] = "PROCESSING"

        # Étape 1: Extraire le texte du PDF
        cv_text = extract_text_from_pdf(pdf_bytes)

        if not cv_text or len(cv_text.strip()) < 50:
            raise Exception("Le CV semble vide ou illisible")

        # Étape 2: Extraire les données avec Groq
        cv_data = extract_cv_with_groq(cv_text)

        # Ajouter le texte brut au résultat (optionnel)
        cv_data["texte_brut"] = cv_text

        # Mise à jour avec le résultat
        JOBS[job_id]["status"] = "COMPLETED"
        JOBS[job_id]["result"] = cv_data
        JOBS[job_id]["error"] = None

    except Exception as e:
        # En cas d'erreur
        JOBS[job_id]["status"] = "FAILED"
        JOBS[job_id]["result"] = None
        JOBS[job_id]["error"] = str(e)
