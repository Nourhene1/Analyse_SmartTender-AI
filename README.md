# ML Service - Extraction intelligente des données CV (FastAPI)

Ce service **ML/IA** permet d’analyser automatiquement un CV (PDF/DOCX) et d’extraire des informations structurées comme :
- Informations personnelles (nom, email, téléphone, adresse, LinkedIn, GitHub…)
- Compétences (skills)
- Expériences professionnelles
- Formations
- Projets
- Certifications
- Langues

Le service est conçu pour être consommé par le **backend Node.js** (API recrutement) via HTTP.


## 🧰 Stack technique

- **Python 3.10+**
- **FastAPI**
- **Uvicorn**
- Extraction PDF (ex: `pdfplumber`, `PyMuPDF`)
- NLP / IA (selon ton implémentation : `spacy`, `transformers`, embeddings, etc.)

---



## ⚙️ Installation

### 1) Cloner le projet
git clone https://github.com/Nourhene1/ML_service.git
cd ML_service


### 2) Créer un environnement virtuel
- Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate


- Linux / Mac
python3 -m venv venv
source venv/bin/activate


### 3) Installer les dépendances
pip install -r requirements.txt


### 4) ▶️ Lancer le service
uvicorn main:app --reload --host 127.0.0.1 --port 8000
Le service sera disponible sur : http://127.0.0.1:8000

### 5) Documentation automatique :

Swagger UI : http://127.0.0.1:8000/docs

Redoc : http://127.0.0.1:8000/redoc

### 6) 🔗 Intégration avec le backend Node.js
Le backend envoie le CV au service ML (FastAPI) pour extraire les données.
Exemple d’URL dans le backend :
AI_API_URL=http://127.0.0.1:8000
Le backend peut appeler le ML service via axios (ou fetch) et récupérer un JSON structuré.