# app/api/routes/tender_routes.py
from fastapi import APIRouter, UploadFile, File, HTTPException, Body
from app.services.tender_service import analyze_tender, score_tender_vs_company

router = APIRouter(prefix="/tender", tags=["Tender Detection"])


@router.post("/analyze")
async def analyze_tender_pdf(file: UploadFile = File(...)):
    """
    Module 1 — Upload PDF appel d'offres → extraction + scoring IA
    """
    # Validation
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Seuls les fichiers PDF sont acceptés")

    content_type = file.content_type or ""
    if "pdf" not in content_type and file.content_type != "application/octet-stream":
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Fichier invalide")

    try:
        pdf_bytes = await file.read()

        if len(pdf_bytes) == 0:
            raise HTTPException(status_code=400, detail="Fichier vide")

        if len(pdf_bytes) > 10 * 1024 * 1024:  # 10MB max
            raise HTTPException(status_code=400, detail="Fichier trop volumineux (max 10MB)")

        result = analyze_tender(pdf_bytes)

        if not result.get("success"):
            raise HTTPException(status_code=422, detail=result.get("error", "Erreur d'analyse"))

        return {
            "success": True,
            "filename": file.filename,
            "data": result
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Tender analyze error: {e}")
        raise HTTPException(status_code=500, detail=f"Erreur serveur: {str(e)}")


@router.post("/score")
async def score_tender(payload: dict = Body(...)):
    """
    Score de pertinence d'un tender vs profil entreprise
    Body: { tender_data: {...}, company_profile: {...} }
    """
    tender_data = payload.get("tender_data")
    company_profile = payload.get("company_profile", {
        "name": "SmartTender ESN",
        "expertise": ["Développement web", "IA", "Cloud", "DevOps"],
        "technologies": ["Python", "React", "Node.js", "Docker"],
        "experience_years": 10
    })

    if not tender_data:
        raise HTTPException(status_code=400, detail="tender_data requis")

    try:
        result = score_tender_vs_company(tender_data, company_profile)
        return {"success": True, "scoring": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def tender_health():
    return {"status": "ok", "module": "Tender Detection"}