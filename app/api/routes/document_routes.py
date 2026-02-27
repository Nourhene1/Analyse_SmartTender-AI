# app/api/routes/document_routes.py
from fastapi import APIRouter, HTTPException, Body
from fastapi.responses import StreamingResponse
import io
from app.services.document_service import generate_response_document, generate_candidate_profile

router = APIRouter(prefix="/documents", tags=["Document Generation"])


@router.post("/generate-response")
async def generate_full_response(payload: dict = Body(...)):
    """
    Module 3 — Génère un dossier de réponse complet (.docx)

    Body:
    {
      "tender_data": { ... },       ← résultat de /tender/analyze
      "candidates": [ {...}, ... ], ← profils matchés
      "company_info": {             ← optionnel
        "name": "Mon ESN",
        "expertise": ["IA", "Web"],
        "email": "contact@esn.com"
      }
    }
    """
    tender_data  = payload.get("tender_data")
    candidates   = payload.get("candidates", [])
    company_info = payload.get("company_info", {
        "name": "SmartTender ESN",
        "expertise": ["Intelligence Artificielle", "Développement Web", "Cloud", "DevOps"],
        "email": "contact@smarttender.ai",
        "phone": "+216 XX XXX XXX",
        "website": "www.smarttender.ai"
    })

    if not tender_data:
        raise HTTPException(status_code=400, detail="tender_data est requis")

    if not candidates:
        raise HTTPException(status_code=400, detail="Au moins un candidat est requis")

    try:
        docx_bytes = generate_response_document(tender_data, candidates, company_info)

        titre = tender_data.get("titre", "appel_offres")
        # Nettoyer le nom de fichier
        safe_title = "".join(c if c.isalnum() or c in " -_" else "_" for c in titre)[:50]
        filename = f"Reponse_{safe_title}.docx"

        return StreamingResponse(
            io.BytesIO(docx_bytes),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )

    except Exception as e:
        print(f"❌ Document generation error: {e}")
        raise HTTPException(status_code=500, detail=f"Erreur génération: {str(e)}")


@router.post("/generate-profile")
async def generate_profile(payload: dict = Body(...)):
    """
    Génère une fiche profil candidat (.docx)

    Body:
    {
      "candidate": { fullName, email, skills, experiences, ... },
      "tender_data": { ... }
    }
    """
    candidate   = payload.get("candidate")
    tender_data = payload.get("tender_data", {})

    if not candidate:
        raise HTTPException(status_code=400, detail="candidate est requis")

    try:
        docx_bytes = generate_candidate_profile(candidate, tender_data)

        name = candidate.get("fullName") or f"{candidate.get('prenom','')}_{candidate.get('nom','')}".strip()
        safe_name = "".join(c if c.isalnum() or c in " -_" else "_" for c in name)
        filename = f"Profil_{safe_name}.docx"

        return StreamingResponse(
            io.BytesIO(docx_bytes),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )

    except Exception as e:
        print(f"❌ Profile generation error: {e}")
        raise HTTPException(status_code=500, detail=f"Erreur génération profil: {str(e)}")


@router.get("/health")
async def doc_health():
    return {"status": "ok", "module": "Document Generation"}