# app/storage/jobs_store.py
from typing import Dict

# Stockage en mémoire des jobs (en prod, utilisez Redis)
JOBS: Dict[str, dict] = {}
