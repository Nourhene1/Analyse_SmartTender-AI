import json
import os

# =========================
# HELPERS
# =========================
def read_json(rel_path):
    p = os.path.join(os.getcwd(), rel_path)
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)

def safe_str(v):
    if v is None:
        return ""
    return str(v).strip()

def normalize_skill(s):
    return safe_str(s).lower()

def normalize_skills(arr):
    if not isinstance(arr, list):
        return []
    seen = set()
    out = []
    for x in arr:
        k = normalize_skill(x)
        if k and k not in seen:
            seen.add(k)
            out.append(k)
    return out

def to_map_by_cv_id(items):
    m = {}
    for it in items:
        if it.get("cvId"):
            m[it["cvId"]] = it
    return m

def exact_match(a, b):
    return safe_str(a).lower() == safe_str(b).lower()

def avg(values):
    return 0 if len(values) == 0 else sum(values) / len(values)

# =========================
# METRICS
# =========================
def compute_skill_metrics(gt_skills, pred_skills):
    gt = set(normalize_skills(gt_skills))
    pred = set(normalize_skills(pred_skills))

    tp = sum(1 for s in pred if s in gt)
    fp = sum(1 for s in pred if s not in gt)
    fn = sum(1 for s in gt if s not in pred)

    precision = 0 if (tp + fp) == 0 else tp / (tp + fp)
    recall = 0 if (tp + fn) == 0 else tp / (tp + fn)
    f1 = 0 if (precision + recall) == 0 else (2 * precision * recall) / (precision + recall)

    return {
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1
    }

# =========================
# ADAPTERS (normalize predictions)
# =========================
def adapt_spacy_item(item):
    """
    spaCy file structure:
    filename, email, fullName, phone, competences
    """
    return {
        "cvId": item.get("filename"),
        "personal_info": {
            "full_name": item.get("fullName"),
            "email": item.get("email"),
            "phone": item.get("phone"),
        },
        "skills": item.get("competences") or item.get("skills") or []
    }

def adapt_llama_item(item):
    """
    llama file structure:
    filename + result.nom/email/telephone + result.competences
    """
    res = item.get("result") or {}
    comp = res.get("competences") or {}

    all_skills = []
    for k in ["langages_programmation", "frameworks", "outils", "bases_donnees", "autres"]:
        if isinstance(comp.get(k), list):
            all_skills.extend(comp.get(k))

    return {
        "cvId": item.get("filename"),
        "personal_info": {
            "full_name": res.get("nom"),
            "email": res.get("email"),
            "phone": res.get("telephone"),
        },
        "skills": all_skills
    }

def adapt_transformers_item(item):
    """
    Transformers (BERT NER) file structure:
    {
      "status": "COMPLETED",
      "filename": "...pdf",
      "result": {
        "nom": "...",
        "email": "...",
        "telephone": "...",
        "skills": [...],
        ...
      }
    }
    """
    res = item.get("result") or {}

    skills = res.get("skills") or res.get("competences") or []

    return {
        "cvId": item.get("filename"),
        "personal_info": {
            "full_name": res.get("nom"),
            "email": res.get("email"),
            "phone": res.get("telephone"),
        },
        "skills": skills
    }

def normalize_predictions(predictions, model_type):
    out = []
    for it in predictions:
        if model_type == "spacy":
            out.append(adapt_spacy_item(it))
        elif model_type == "llama":
            out.append(adapt_llama_item(it))
        elif model_type == "transformers":
            out.append(adapt_transformers_item(it))
        else:
            out.append(it)
    return out

# =========================
# SECTION EXISTENCE CHECKS
# =========================
def has_manual_section(gt, section_name):
    if section_name == "skills":
        return isinstance(gt.get("skills"), list) and len(gt.get("skills")) > 0

    if section_name == "personal_info":
        pi = gt.get("personal_info") or {}
        return any([
            safe_str(pi.get("email")) != "",
            safe_str(pi.get("phone")) != "",
            safe_str(pi.get("full_name")) != ""
        ])

    return False

# =========================
# EVALUATION (only manual sections)
# =========================
def evaluate_model_only_manual_sections(ground_truth, predictions, label):
    gt_map = to_map_by_cv_id(ground_truth)
    pred_map = to_map_by_cv_id(predictions)

    matched_keys = []

    # --- skills ---
    skill_precisions = []
    skill_recalls = []
    skill_f1s = []
    skills_total = 0

    # --- personal info ---
    email_ok = 0
    phone_ok = 0
    name_ok = 0
    personal_total_email = 0
    personal_total_phone = 0
    personal_total_name = 0

    total_cvs_compared = 0

    for cv_id, gt in gt_map.items():
        pred = pred_map.get(cv_id)
        if not pred:
            continue

        matched_keys.append(cv_id)
        total_cvs_compared += 1

        gt_pi = gt.get("personal_info") or {}
        pr_pi = pred.get("personal_info") or {}

        # PERSONAL INFO
        if safe_str(gt_pi.get("email")) != "":
            personal_total_email += 1
            if exact_match(gt_pi.get("email"), pr_pi.get("email")):
                email_ok += 1

        if safe_str(gt_pi.get("phone")) != "":
            personal_total_phone += 1
            if exact_match(gt_pi.get("phone"), pr_pi.get("phone")):
                phone_ok += 1

        if safe_str(gt_pi.get("full_name")) != "":
            personal_total_name += 1
            if exact_match(gt_pi.get("full_name"), pr_pi.get("full_name")):
                name_ok += 1

        # SKILLS
        if has_manual_section(gt, "skills"):
            skills_total += 1
            m = compute_skill_metrics(gt.get("skills"), pred.get("skills"))
            skill_precisions.append(m["precision"])
            skill_recalls.append(m["recall"])
            skill_f1s.append(m["f1"])

    return {
        "model": label,
        "totalCVsCompared": total_cvs_compared,
        "matchedCVKeys": matched_keys,

        "skills": {
            "CVsWithManualSkills": skills_total,
            "avgPrecision": avg(skill_precisions),
            "avgRecall": avg(skill_recalls),
            "avgF1": avg(skill_f1s),
        },

        "exactMatch": {
            "email": {
                "total": personal_total_email,
                "accuracy": 0 if personal_total_email == 0 else email_ok / personal_total_email
            },
            "phone": {
                "total": personal_total_phone,
                "accuracy": 0 if personal_total_phone == 0 else phone_ok / personal_total_phone
            },
            "full_name": {
                "total": personal_total_name,
                "accuracy": 0 if personal_total_name == 0 else name_ok / personal_total_name
            }
        }
    }

# =========================
# RUN
# =========================
if __name__ == "__main__":
    ground_truth = read_json("data/ground_truth.json")

    spacy_raw = read_json("data/spacy_results.json")
    llama_raw = read_json("data/llama.json")
    transformers_raw = read_json("data/transformes.json")

    # normalize predictions
    spacy = normalize_predictions(spacy_raw, "spacy")
    llama = normalize_predictions(llama_raw, "llama")
    transformers = normalize_predictions(transformers_raw, "transformers")

    spacy_report = evaluate_model_only_manual_sections(ground_truth, spacy, "spaCy / règles")
    llama_report = evaluate_model_only_manual_sections(ground_truth, llama, "Groq + LLaMA 3")
    transformers_report = evaluate_model_only_manual_sections(ground_truth, transformers, "BERT NER (Transformers)")

    print("\n==================== METRICS REPORT (MANUAL SECTIONS ONLY) ====================\n")
    print(json.dumps(spacy_report, indent=2, ensure_ascii=False))
    print("\n--------------------------------------------------------\n")
    print(json.dumps(llama_report, indent=2, ensure_ascii=False))
    print("\n--------------------------------------------------------\n")
    print(json.dumps(transformers_report, indent=2, ensure_ascii=False))
    print("\n===============================================================================\n")
