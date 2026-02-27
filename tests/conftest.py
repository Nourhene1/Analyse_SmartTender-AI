import sys
import os
from fastapi.testclient import TestClient

# Ajouter la racine du projet au PYTHONPATH
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.main import app

client = TestClient(app)
