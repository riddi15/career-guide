"""Hybrid, explainable career recommendation - no UI and no database code.

For every career the final score is a weighted sum of five components, each in [0, 1]:

    score = 100 x  SUM_k( w_k x c_k )  x  adjustments            (weights w_k are re-normalised over available components)

    c_tfidf     TF-IDF cosine similarity between the student text and the career text, divided by the best career's value
    c_semantic  MiniLM cosine similarity between the student profile and the career description, divided by the best
                career's value (component is dropped when MiniLM is unavailable)
    c_student   relevant skill credit / (total skill credit + shrinkage)  - are the skills you hold useful for this career?
    c_interest  share of the career's interest keywords that appear in the student's interests
    c_required  importance-weighted share of the career's required skills the student has (Known = 1, Partial = 0.5)

adjustments (kept from the original engine): x(1 - missing_hours/3000, max 20%) when study time < 8 h/week, and
x(1 - total_hours/4000, max 15%) for a complete beginner.

The score is a relative ranking score for explanation and comparison, not a probability.
Every number shown in an explanation is taken from this calculation.
"""
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import analysis
import config
import embeddings
import kb
from data import SKILLS, CAREERS

LABELS = {"tfidf": "Keyword match (TF-IDF)", "semantic": "Semantic match (MiniLM)", "student_skills": "Relevance of your skills",
          "interests": "Interest match", "required_skills": "Required-skill coverage"}
ROLES = list(CAREERS)


def weighted(role):
    """Repeat each skill by its importance weight, so key skills count more in the TF-IDF document."""
    core = CAREERS[role]["skills"]
    return [s for i, s in enumerate(core) for _ in range(len(core) - i)]


def career_text(role):
    c = CAREERS[role]
    return f'{role}. {c["domain"]}. Interests: {c["interests"]}. Key skills: {", ".join(c["skills"])}.'


def career_matrix():
    return embeddings.get_service().corpus("careers", [career_text(r) for r in ROLES])


def _stem(w):
    w = w.lower()
    return w[:-1] if len(w) > 4 and w.endswith("s") else w


def _words(text):
    return {_stem(w) for w in re.findall(r"[a-z0-9+#]+", text.lower())}


def _tfidf(interests, preference, background, levels):
    docs = [f'{r} {c["domain"]} {c["interests"]} {" ".join(weighted(r))}' for r, c in CAREERS.items()]
    mine = [s for s, lv in levels.items() for _ in range(2 if lv == "Known" else 1)]  # Known skills count double
    query = f'{interests} {preference} {background} {" ".join(mine)}'
    vec = TfidfVectorizer(stop_words="english")
    matrix = vec.fit_transform(docs)
    return np.array(cosine_similarity(vec.transform([query]), matrix)[0], dtype=float)


def _semantic(interests, preference, levels):
    """(similarities or None, note). None means 'not available for this request'."""
    held = list(levels)
    parts = ([f"Interested in {interests.strip()}."] if interests.strip() else []) + \
            ([f"Career goal: {preference.strip()}."] if preference.strip() else []) + \
            ([f'Skills: {", ".join(held)}.'] if held else [])
    if not parts:
        return None, "No interests, preference or skills to compare."
    try:
        svc = embeddings.get_service()
        vec = svc.encode([" ".join(parts)])[0]
        return np.clip(career_matrix() @ vec, 0, None), ""
    except embeddings.SemanticUnavailable as exc:
        return None, f"MiniLM unavailable: {exc}"


def _relative(arr):
    top = float(arr.max()) if len(arr) else 0.0
    return arr / top if top > 0 else np.zeros_like(arr)


def recommend_detailed(interests, skills, hours, top=5, background="", preference=""):
    """Rank careers and return, per career, the score plus a full breakdown (see keys below)."""
    cfg = config.CONFIG
    levels = kb.levels_of(skills)
    adj_cfg = cfg["adjustments"]
    tfidf_raw = _tfidf(interests, preference, background, levels)
    sem_raw, sem_note = _semantic(interests, preference, levels)
    tfidf = _relative(tfidf_raw)
    sem = _relative(sem_raw) if sem_raw is not None else None
    my_words = _words(f"{interests} {preference}")
    n_eff = sum(kb.credit(lv) for lv in levels.values())
    w_cfg = config.weights()
    active = {k: w for k, w in w_cfg.items() if k != "semantic" or sem is not None}
    total_w = sum(active.values()) or 1.0
    norm_w = {k: w / total_w for k, w in active.items()}

    results = []
    for k, role in enumerate(ROLES):
        c = CAREERS[role]
        imp = kb.importance(role)
        cov = sum(imp[s] * kb.credit(levels.get(s)) for s in imp) / sum(imp.values())
        rel_credit = sum(kb.credit(lv) for s, lv in levels.items() if s in kb.closure(role))
        student = rel_credit / (n_eff + cfg["relevance_shrinkage"]) if n_eff else 0.0
        kw = c["interests"].split()
        matched_kw = [w for w in kw if _stem(w) in my_words]
        interest = len(matched_kw) / len(kw)
        pref_hit = bool(preference.strip()) and role.lower() in preference.lower()
        if pref_hit:
            interest = max(interest, cfg["preference_floor"])
        comp = {"tfidf": float(tfidf[k]), "semantic": float(sem[k]) if sem is not None else None,
                "student_skills": student, "interests": interest, "required_skills": cov}
        parts = [{"key": key, "label": LABELS[key], "value": comp[key], "weight": norm_w[key], "points": 100 * norm_w[key] * comp[key]}
                 for key in LABELS if key in norm_w]
        base = sum(p["points"] for p in parts)

        missing = analysis.gap(role, levels)[1]
        adjustments = []
        if hours < adj_cfg["low_hours_threshold"]:  # rule kept from the original engine: favour shorter paths when time is limited
            f = 1 - min(sum(SKILLS[s]["hours"] for s in missing) / adj_cfg["low_hours_divisor"], adj_cfg["low_hours_cap"])
            adjustments.append({"label": "Limited study time", "factor": f,
                                "reason": f"{hours} h/week is below {adj_cfg['low_hours_threshold']}; {sum(SKILLS[s]['hours'] for s in missing)} h of learning remain for this career."})
        if not levels:  # rule kept from the original engine: beginner friendliness
            f = 1 - min(sum(SKILLS[s]["hours"] for s in analysis.gap(role, [])[1]) / adj_cfg["beginner_divisor"], adj_cfg["beginner_cap"])
            adjustments.append({"label": "Beginner friendliness", "factor": f,
                                "reason": "You have no skills yet, so careers needing fewer learning hours rank slightly higher."})
        mult = float(np.prod([a["factor"] for a in adjustments])) if adjustments else 1.0
        score = round(min(100.0, base * mult), 1)

        matched_skills = [{"skill": s, "level": levels[s], "importance": imp[s]} for s in c["skills"] if levels.get(s) in ("Known", "Partial")]
        required_missing = [s for s in c["skills"] if s not in levels]
        required_partial = [s for s in c["skills"] if levels.get(s) == "Partial"]
        d = {"role": role, "domain": c["domain"], "score": score, "components": parts, "base_score": base, "multiplier": mult,
             "adjustments": adjustments, "matched_skills": matched_skills, "required_missing": required_missing,
             "required_partial": required_partial,
             "all_missing": missing, "missing_hours": sum(SKILLS[s]["hours"] for s in missing),
             "matched_interests": matched_kw, "preference_hit": pref_hit, "semantic_used": sem is not None,
             "semantic_note": sem_note, "tfidf_raw": float(tfidf_raw[k]), "semantic_raw": float(sem_raw[k]) if sem_raw is not None else None,
             "coverage": cov}
        d["summary"] = _explain(d, hours)
        d["short_reason"] = (f'Interests matched: {", ".join(matched_kw) or "none"}. '
                             f'Skills you have: {", ".join(m["skill"] for m in matched_skills) or "none yet"}.')
        results.append(d)
    order = sorted(range(len(results)), key=lambda i: (-results[i]["score"], i))  # stable: ties keep data.py order
    return [results[i] for i in order[:top]]


def _explain(d, hours):
    """Plain-language bullets. Each bullet is generated from, and quotes, the numbers computed above."""
    role, out = d["role"], []
    level_word = {"Known": "proficient", "Partial": "partially proficient"}
    n = len(CAREERS[role]["skills"])
    for m in d["matched_skills"][:4]:
        out.append(f'{m["skill"]}: you are {level_word[m["level"]]} and {role} requires it (importance {m["importance"]} of {n}).')
    if not d["matched_skills"]:
        out.append("None of your current skills are on this career's required list.")
    out.append(f'You cover {d["coverage"] * 100:.0f}% of the importance-weighted required skills.')
    if d["preference_hit"]:
        out.append(f"You named {role} as a career preference.")
    if d["matched_interests"]:
        out.append(f'Your interests match this career: {", ".join(d["matched_interests"])}.')
    else:
        out.append("None of your stated interests match this career's interest keywords.")
    if d["semantic_used"]:
        out.append(f'MiniLM finds your profile semantically close to this career (cosine {d["semantic_raw"]:.2f}).')
    else:
        why = d["semantic_note"].rstrip(".")
        out.append("Semantic similarity was not used" + (f": {why}" if why else "") + ". The other components were re-weighted.")
    out.append(f'Keyword (TF-IDF) similarity: {d["tfidf_raw"]:.2f}.')
    if d["required_missing"]:
        out.append(f'Missing required skills: {", ".join(d["required_missing"])}.')
    if d["required_partial"]:
        out.append(f'Partly learned (still to complete): {", ".join(d["required_partial"])}.')
    if d["required_missing"] or d["required_partial"]:
        out.append(f'About {d["missing_hours"]:.0f} h of learning remain including prerequisites.')
    else:
        out.append("You hold every core skill for this career.")
    top2 = sorted(d["components"], key=lambda p: -p["points"])[:2]
    out.append("Biggest score drivers: " + "; ".join(f'{p["label"]} (+{p["points"]:.1f} points)' for p in top2) + ".")
    for a in d["adjustments"]:
        out.append(f'{a["label"]}: score multiplied by {a["factor"]:.3f}. {a["reason"]}')
    return out


def recommend(interests, skills, hours, top=5, background="", preference=""):
    """Backward compatible API: [(role, score, short reason)]."""
    return [(d["role"], d["score"], d["short_reason"]) for d in
            recommend_detailed(interests, skills, hours, top, background, preference)]


def compare_careers(roles, skills, hours, interests="", background="", preference=""):
    """Side-by-side comparison built from the same calculations as the recommendations and gap analysis."""
    levels = kb.levels_of(skills)
    details = {d["role"]: d for d in recommend_detailed(interests, levels, hours, top=len(CAREERS), background=background, preference=preference)}
    rows = []
    for role in roles:
        d, cg, plan = details[role], analysis.classify_gap(role, levels), analysis.roadmap(role, levels, hours)
        rows.append({"role": role, "domain": CAREERS[role]["domain"], "match": d["score"], "compatibility": round(100 * d["coverage"], 1),
                     "acquired": [r["skill"] for r in cg["acquired"]], "partial": [r["skill"] for r in cg["partial"]],
                     "missing": [r["skill"] for r in cg["missing"]], "hours": round(sum(p["hours"] for p in plan), 1),
                     "weeks": plan[-1]["end"] if plan else 0, "sequence": [p["skill"] for p in plan],
                     "requirements": [(s, w) for s, w in kb.importance(role).items()], "explanation": d, "gap": cg})
    todo = [set(r["missing"]) | set(r["partial"]) for r in rows]
    shared = set.intersection(*todo) if todo else set()
    return {"careers": rows, "shared_to_learn": sorted(shared),
            "unique_to_learn": {r["role"]: sorted(t - set.union(*(o for o in todo if o is not t))) if len(todo) > 1 else sorted(t)
                                for r, t in zip(rows, todo)}}
