# app/main.py
"""
API FastAPI pour l'extraction de CV avec background tasks
Utilise Groq/Llama pour l'extraction intelligente
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.cv_routes       import router as cv_router
from app.api.routes.analyze_routes  import router as analyze_router
from app.api.routes.tender_routes   import router as tender_router
from app.api.routes.document_routes import router as document_router
from app.storage.jobs_store import JOBS


app = FastAPI(
    title="CV Extractor API",
    description="Extraction intelligente de données de CV avec IA",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(cv_router)
app.include_router(analyze_router)
app.include_router(tender_router)
app.include_router(document_router)

@app.get("/")
def root():
    return {
        "message": "CV Extractor API",
        "version": "1.0.0",
        "endpoints": {
            # ── Module 2 — CV Matching (existant) ──
            "extract":      "POST /cv/extract",
            "status":       "GET  /cv/status/{job_id}",
            "health":       "GET  /health",
            "ai_detection": "POST /analyze/ai-detection",
            "job_match":    "POST /analyze/job-match",
            # ── Module 1 — Tender Detection (nouveau) ──
            "tender_analyze": "POST /tender/analyze",
            "tender_score":   "POST /tender/score",
            # ── Module 3 — Document Generation (nouveau) ──
            "doc_response": "POST /documents/generate-response",
            "doc_profile":  "POST /documents/generate-profile",
        }
    }

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "jobs_count": len(JOBS),
        "modules": {
            "cv_matching":        "✅ actif",
            "tender_detection":   "✅ actif",
            "document_generation":"✅ actif",
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)