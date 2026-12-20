"""Local classification contract; only trusted image-built artifacts are loaded."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path
import re
import unicodedata

from app.classifier_data import FAMILIES

LABELS = tuple(sorted(FAMILIES))
MAX_CHARS = 32000
ARTIFACTS = Path("/app/ml_artifacts")

def normalize(value):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value)).strip()

@lru_cache(maxsize=1)
def metadata():
    return json.loads((ARTIFACTS / "metrics.json").read_text())

@lru_cache(maxsize=1)
def model():
    import joblib
    meta = metadata()
    path = ARTIFACTS / (meta["selected"] + ".joblib")
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["models"][meta["selected"]]["sha256"]:
        raise RuntimeError("Classifier artifact integrity check failed")
    return joblib.load(path)

def classify(value, truncated=False):
    import numpy as np
    meta = metadata()
    normalized = normalize(value)
    truncated = truncated or len(normalized) > MAX_CHARS
    value = normalized[:MAX_CHARS]
    pipeline = model()
    features = pipeline.named_steps['tfidf'].transform([value])
    scores = pipeline.named_steps['model'].decision_function(features)[0]
    order = np.argsort(scores)
    candidate = str(pipeline.classes_[order[-1]])
    gap = float(scores[order[-1]] - scores[order[-2]])
    uncertain = gap < meta["threshold"] or len(value.split()) < 8 or truncated or features.nnz == 0
    return dict(predicted_category="other_unknown" if uncertain else candidate,
                candidate_category=candidate, margin=gap, status="uncertain" if uncertain else "predicted",
                model_version=meta["model_version"], truncated=truncated)
