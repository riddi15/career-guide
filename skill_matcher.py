"""Skill extraction from free text.

Pipeline for every comma/"and"-separated phrase (each step only runs if the previous one found nothing):
  1. Alias matching  - spaCy PhraseMatcher (regex fallback if spaCy is not installed).      [rule based NLP]
  2. Fuzzy matching  - difflib for spelling mistakes ("pyhton").                              [string similarity]
  3. Semantic match  - MiniLM cosine similarity, ONLY for short phrases, only above a high
                       threshold and only if clearly ahead of the runner-up skill.            [pretrained model]

Result has two separate groups:
  direct    - skills the text actually names (these may be saved to the profile)
  suggested - related skills (MiniLM similarity or prerequisite graph). NEVER saved automatically: the
              student has to confirm them, because "related" does not mean "possessed".
"""
import difflib
import re
import config
import embeddings
import kb
from data import SKILLS, SKILL_DESCRIPTIONS

try:  # spaCy is the original engine; a regex matcher keeps the app working if it is missing
    import spacy
    from spacy.matcher import PhraseMatcher
    NLP = spacy.blank("en")
    MATCHER = PhraseMatcher(NLP.vocab, attr="LOWER")
    for _alias, _skill in kb.ALIASES.items():
        MATCHER.add(_skill, [NLP.make_doc(_alias)])
except Exception:  # ImportError or a broken install
    spacy = NLP = MATCHER = None

_ALIAS_RE = re.compile(r"(?<!\w)(" + "|".join(re.escape(a) for a in sorted(kb.ALIASES, key=len, reverse=True)) + r")(?!\w)")
SKILL_NAMES = list(SKILLS)


def skill_text(skill):
    """Text that represents a skill to MiniLM: name, description and aliases."""
    aliases = ", ".join(SKILLS[skill]["aliases"])
    return f"{skill}. {SKILL_DESCRIPTIONS.get(skill, '')}" + (f" Also known as: {aliases}." if aliases else "")


def engine_name():
    return "spaCy PhraseMatcher" if MATCHER is not None else "regex phrase matcher (spaCy not installed)"


def _alias_hits(part):
    """Skills named in `part`, longest alias first, no overlaps."""
    if MATCHER is not None:
        doc = NLP(part)
        spans = spacy.util.filter_spans([doc[s:e] for _, s, e in MATCHER(doc)])
        return [kb.ALIASES[x.text] for x in spans if x.text in kb.ALIASES]
    return [kb.ALIASES[m.group(1)] for m in _ALIAS_RE.finditer(part)]


def skill_matrix():
    """(n_skills, 384) matrix of skill embeddings, cached on disk. Raises SemanticUnavailable if MiniLM is missing."""
    return embeddings.get_service().corpus("skills", [skill_text(s) for s in SKILL_NAMES])


def semantic_candidates(phrase, k=8):
    """[(skill, cosine)] sorted high to low, or [] when MiniLM is unavailable."""
    try:
        svc = embeddings.get_service()
        sims = skill_matrix() @ svc.encode([phrase])[0]
    except embeddings.SemanticUnavailable:
        return []
    order = sims.argsort()[::-1][:k]
    return [(SKILL_NAMES[i], float(sims[i])) for i in order]


def analyze_skills(text, suggest=True):
    """Full analysis of a free-text skill description. See module docstring for the meaning of each group."""
    t = config.thresholds()
    direct, suggested, unknown = {}, {}, []
    semantic_on = embeddings.get_service().available

    for part in re.split(r"[,;\n]|\band\b", text.lower()):
        part = part.strip(" .")
        if not part:
            continue
        found = {}  # skill -> (method, score)
        for s in _alias_hits(part):
            found.setdefault(s, ("alias", 1.0))
        if not found and len(part) >= t["fuzzy_min_chars"]:
            for m in difflib.get_close_matches(part, kb.ALIASES, 1, t["fuzzy_ratio"]):
                found.setdefault(kb.ALIASES[m], ("fuzzy", round(difflib.SequenceMatcher(None, part, m).ratio(), 2)))
        cands = semantic_candidates(part) if semantic_on else []
        if not found and cands and len(part.split()) <= t["direct_max_words"]:
            top = cands[0]
            runner_up = cands[1][1] if len(cands) > 1 else 0.0
            if top[1] >= t["semantic_direct"] and top[1] - runner_up >= t["semantic_margin"]:
                found[top[0]] = ("semantic", round(top[1], 3))
        for s, (method, score) in found.items():
            direct.setdefault(s, {"skill": s, "method": method, "score": score, "phrase": part})
        had_suggestion = False
        if suggest:
            for s, score in cands:
                if score >= t["semantic_suggest"] and s not in found:
                    had_suggestion = True
                    suggested.setdefault(s, {"skill": s, "source": "semantic", "score": round(score, 3), "phrase": part,
                                             "reason": f'Semantically related to "{part}" (similarity {score:.2f})', "depth": 0})
        if not found and not had_suggestion:
            unknown.append(part)

    if suggest:  # graph suggestions: prerequisites of a skill you named (up to 2 levels deep)
        for s in list(direct):
            for p in kb.GRAPH.predecessors(s):
                _graph_suggest(suggested, p, f"Prerequisite of {s}", 1)
                for pp in kb.GRAPH.predecessors(p):
                    _graph_suggest(suggested, pp, f"Prerequisite of {p}, which {s} builds on", 2)
    for s in list(suggested):
        if s in direct:
            del suggested[s]
    ranked = sorted(suggested.values(), key=lambda x: (-(x["score"] or 0), x["depth"], x["skill"]))
    return {"direct": list(direct.values()), "suggested": ranked[: t["max_suggestions"]], "unknown": unknown,
            "semantic_available": semantic_on, "matcher": engine_name()}


def _graph_suggest(bucket, skill, reason, depth):
    """Add (or enrich) a suggestion that comes from the prerequisite graph."""
    if skill not in bucket:
        bucket[skill] = {"skill": skill, "source": "prerequisite", "score": None, "phrase": "", "reason": reason, "depth": depth}
        return
    item = bucket[skill]
    if reason not in item["reason"]:
        item["reason"] += f"; {reason}"
    item["depth"] = min(item.get("depth", depth), depth)
    if item["source"] == "semantic":
        item["source"] = "semantic+prerequisite"


def extract_skills(text):
    """Backward compatible API: (directly identified skills, unrecognised phrases). Suggestions are not included."""
    r = analyze_skills(text, suggest=False)
    return [d["skill"] for d in r["direct"]], r["unknown"]
