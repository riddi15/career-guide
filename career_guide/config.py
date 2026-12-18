"""Central, configurable settings for the AI/ML engine.

Every threshold and weight used by the skill matcher, recommender and gap analysis lives here, so it can be
tuned without touching algorithm code. To override a value, create `ai_config.json` next to this file (or point
the CAREERGUIDE_CONFIG environment variable at a JSON file) containing only the keys you want to change, e.g.

    {"weights": {"semantic": 0.35, "tfidf": 0.10}, "thresholds": {"semantic_direct": 0.75}}

Environment variables: CAREERGUIDE_OFFLINE=1 (never contact Hugging Face), CAREERGUIDE_MODEL_DIR, CAREERGUIDE_CACHE.
"""
import copy
import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent

DEFAULTS = {
    "model_name": "sentence-transformers/all-MiniLM-L6-v2",
    "embedding_dim": 384,
    "model_dir": str(BASE / "models" / "all-MiniLM-L6-v2"),  # used first if present (see download_model.py)
    "cache_dir": str(BASE / ".cache"),                       # embedding cache (safe to delete)
    "offline": False,
    # Thresholds are cosine similarities between L2-normalised MiniLM vectors (range -1..1, useful range 0..1).
    # These are starting values: run `python calibrate.py` with the model installed to inspect real scores.
    "thresholds": {
        "fuzzy_ratio": 0.82,       # difflib ratio for typo matching ("pyhton" -> python)
        "fuzzy_min_chars": 4,      # never fuzzy-match very short strings
        "semantic_direct": 0.70,   # a short phrase this close to ONE skill is treated as that skill
        "semantic_margin": 0.06,   # ...and it must beat the runner-up by this much (avoids ambiguous matches)
        "direct_max_words": 4,     # longer phrases (sentences) are never converted to a direct skill semantically
        "semantic_suggest": 0.40,  # at or above this a skill is only SUGGESTED, never assumed
        "max_suggestions": 6,
        "gap_related": 0.45,       # held skill shown next to a missing one as "related, not equivalent"
        "additional_skill": 0.45,  # skill proposed as an optional extra for a career
        "max_additional": 4,
    },
    # Hybrid recommendation weights. They are re-normalised over the components that are available, so
    # if MiniLM is missing the other four still add up to 100%.
    "weights": {
        "tfidf": 0.20,            # keyword similarity (TF-IDF + cosine) of the student text to the career text
        "semantic": 0.25,         # MiniLM similarity of the student profile to the career description
        "student_skills": 0.10,   # how relevant the student's skills are to the career
        "interests": 0.20,        # overlap between stated interests and the career's interest keywords
        "required_skills": 0.25,  # weighted share of the career's required skills the student has
    },
    "partial_credit": 0.5,        # a "Partial" skill counts as this fraction of a "Known" skill
    "relevance_shrinkage": 2.0,   # student_skills = relevant credit / (total credit + this)
    "preference_floor": 0.8,      # interest score when the career name appears in "career preference"
    "adjustments": {
        "low_hours_threshold": 8, "low_hours_divisor": 3000, "low_hours_cap": 0.20,
        "beginner_divisor": 4000, "beginner_cap": 0.15,
    },
}


def _merge(base, extra):
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def load(path=None):
    """Build the settings dict: defaults, then ai_config.json / CAREERGUIDE_CONFIG, then environment variables."""
    cfg = copy.deepcopy(DEFAULTS)
    path = path or os.environ.get("CAREERGUIDE_CONFIG") or BASE / "ai_config.json"
    try:
        if Path(path).exists():
            _merge(cfg, json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:  # a broken override file must not stop the app
        print(f"[config] ignoring {path}: {exc}")
    if os.environ.get("CAREERGUIDE_OFFLINE", "").lower() in ("1", "true", "yes"):
        cfg["offline"] = True
    cfg["model_dir"] = os.environ.get("CAREERGUIDE_MODEL_DIR", cfg["model_dir"])
    cfg["cache_dir"] = os.environ.get("CAREERGUIDE_CACHE", cfg["cache_dir"])
    return cfg


CONFIG = load()


def thresholds():
    return CONFIG["thresholds"]


def weights():
    """Weights as configured; negative values are treated as 0."""
    return {k: max(0.0, float(v)) for k, v in CONFIG["weights"].items()}
