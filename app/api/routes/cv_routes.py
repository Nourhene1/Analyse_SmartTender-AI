# app/api/routes/cv_routes.py
from fastapi import APIRouter, BackgroundTasks, UploadFile, File, HTTPException
import uuid

from app.storage.jobs_store import JOBS
from app.tasks.cv_tasks import process

router = APIRouter()

@router.post("/cv/extract")
async def extract_cv(background_tasks: BackgroundTasks, cv: UploadFile = File(...)):
    """
    Upload un CV et lance l'extraction en arrière-plan

    Retourne immédiatement un job_id pour suivre le traitement
    """
    # Vérifier le format
    if not cv.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF allowed")

    # Lire le fichier
    pdf_bytes = await cv.read()

    # Vérifier la taille (max 10MB)
    if len(pdf_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 10MB)")

    # Créer un job ID unique
    job_id = str(uuid.uuid4())

    # Initialiser le job
    JOBS[job_id] = {
        "status": "PENDING",
        "result": None,
        "error": None,
        "filename": cv.filename
    }

    # Lancer le traitement en arrière-plan
    background_tasks.add_task(process, job_id, pdf_bytes)

    return {
        "job_id": job_id,
        "status": "PENDING",
        "message": "CV extraction started. Use /cv/status/{job_id} to check progress."
    }

@router.get("/cv/status/{job_id}")
def status(job_id: str):
    """
    Récupère le statut d'un job d'extraction
    """
    if job_id not in JOBS:
        raise HTTPException(status_code=404, detail="Job not found")

    job = JOBS[job_id]

    response = {
        "job_id": job_id,
        "status": job["status"],
        "filename": job.get("filename")
    }

    # Ajouter le résultat si terminé
    if job["status"] == "COMPLETED" and job["result"]:
        response["result"] = job["result"]

    # Ajouter l'erreur si échec
    if job["status"] == "FAILED" and job["error"]:
        response["error"] = job["error"]

    return response

@router.delete("/cv/job/{job_id}")
def delete_job(job_id: str):
    """Supprime un job (nettoyage)"""
    if job_id not in JOBS:
        raise HTTPException(status_code=404, detail="Job not found")

    del JOBS[job_id]
    return {"message": "Job deleted successfully"}

@router.get("/cv/jobs")
def list_jobs():
    """Liste tous les jobs (pour debug)"""
    return {
        "total": len(JOBS),
        "jobs": [
            {
                "job_id": job_id,
                "status": job["status"],
                "filename": job.get("filename")
            }
            for job_id, job in JOBS.items()
        ]
    }
