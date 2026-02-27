# app/main.py
"""
API FastAPI pour l'extraction de CV avec background tasks
Utilise Groq/Llama pour l'extraction intelligente
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.cv_routes import router as cv_router
from app.storage.jobs_store import JOBS
from app.api.routes.analyze_routes   import router as analyze_router

from app.api.routes.quiz_routes import router as quiz_router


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
app.include_router(quiz_router)   # ✅ AJOUT

@app.get("/")
def root():
    """Page d'accueil de l'API"""
    return {
        "message": "CV Extractor API",
        "version": "1.0.0",
        "endpoints": {
            "extract": "POST /cv/extract",
            "status": "GET /cv/status/{job_id}",
            "health": "GET /health",
            "ai_detection": "POST /analyze/ai-detection",
            "job_match": "POST /analyze/job-match"
        }
    }

@app.get("/health")
def health():
    """Health check"""
    return {
        "status": "healthy",
        "jobs_count": len(JOBS)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
