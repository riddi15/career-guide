"""Skill gap analysis and roadmap generation (graph based, NetworkX) - no UI and no database code.

gap / weight / priority / explain_gap / transferable / roadmap keep the behaviour of the original core.py.
New: classify_gap (4 groups), roadmap ordering tie-break, roadmap_progress.
"""
import networkx as nx
import config
import embeddings
import kb
from kb import GRAPH
from data import SKILLS, CAREERS


# ---------------------------------------------------------------- original gap / roadmap logic
def gap(career, skills):
    """skills: {name: 'Partial'|'Known'} or a list. Returns (required, not-yet-known)."""
    levels = kb.levels_of(skills)
    need, todo = set(), list(CAREERS[career]["skills"])
    while todo:
        s = todo.pop()
        if s not in need:
            need.add(s)
            if levels.get(s) != "Known":  # a known skill does not pull in its prerequisites
                todo += SKILLS[s]["prereq"]
    return need, sorted(s for s in need if levels.get(s) != "Known")


def weight(career, skill):
    """Importance weight; a prerequisite inherits from the skills it unlocks."""
    core = CAREERS[career]["skills"]
    related = nx.descendants(GRAPH, skill) | {skill}
    return max((len(core) - i for i, s in enumerate(core) if s in related), default=0)


def priority(career, skill):
    return "High" if weight(career, skill) > len(CAREERS[career]["skills"]) - 3 else "Normal"


def explain_gap(career, skill, level):
    core = CAREERS[career]["skills"]
    if skill in core:
        why = f"{career} requires it."
    else:
        target = next(s for s in core if s in nx.descendants(GRAPH, skill))
        why = "Needed first: " + " > ".join(nx.shortest_path(GRAPH, skill, target)) + "."
    have = {"Known": "You already have it.", "Partial": "You marked it partial."}
    return f'{why} {have.get(level, "Not in your skills yet.")}'


def transferable(career, levels):
    """Skills already held that count towards this career."""
    need = set(CAREERS[career]["skills"])
    for s in list(need):
        need |= nx.ancestors(GRAPH, s)
    return sorted(s for s in need if levels.get(s) == "Known")


def roadmap(career, levels, hours):
    """Learning plan over the missing skills.

    Order = topological sort of the prerequisite graph (a prerequisite always comes before the skill that needs it).
    Among skills that are ready at the same time: higher importance first (prerequisites inherit the importance of what
    they unlock, so foundations rise), then the skill that unlocks more other missing skills, then name.
    Hours: full hours for a missing skill, half for a Partial one. Weeks are cumulative at `hours` per week."""
    levels = kb.levels_of(levels)
    _, missing = gap(career, levels)
    core = CAREERS[career]["skills"]
    miss = set(missing)
    unlocks = {s: len(nx.descendants(GRAPH, s) & miss) for s in missing}
    rank = lambda s: f"{99 - weight(career, s):02d}{99 - min(unlocks[s], 99):02d}{s}"
    plan, total = [], 0.0
    for s in nx.lexicographical_topological_sort(GRAPH.subgraph(missing), key=rank):
        h = SKILLS[s]["hours"] * (kb.credit("Known") - kb.credit(levels.get(s)) if levels.get(s) == "Partial" else 1)
        start, total = int(total // hours) + 1, total + h
        end = max(start, int(-(-total // hours)))
        users = [x for x in GRAPH.successors(s) if x in miss]
        why = ("Core skill for this role." if s in core else "Prerequisite.") + (f' Unlocks {", ".join(users)}.' if users else "")
        plan.append({"skill": s, "hours": h, "start": start, "end": end, "why": why, "unlocks": users,
                     "foundational": not SKILLS[s]["prereq"], "status": "In Progress" if levels.get(s) == "Partial" else "Not Started"})
    return plan


def roadmap_progress(career, levels, hours):
    """Completed vs pending skills and the hours behind them, for the tracker and roadmap header."""
    levels = kb.levels_of(levels)
    need, _ = gap(career, levels)
    plan = roadmap(career, levels, hours)
    done = sorted(s for s in need if levels.get(s) == "Known")
    partial = sorted(s for s in need if levels.get(s) == "Partial")
    pending = sorted(s for s in need if s not in levels)
    done_h = sum(SKILLS[s]["hours"] for s in done)
    left_h = sum(p["hours"] for p in plan)
    return {"completed": done, "in_progress": partial, "pending": pending, "hours_done": done_h, "hours_remaining": left_h,
            "weeks_remaining": plan[-1]["end"] if plan else 0,
            "percent_by_hours": round(100 * done_h / (done_h + left_h), 1) if done_h + left_h else 100.0}


# ---------------------------------------------------------------- 4-way gap classification
def _related_held(skill, levels):
    """Held skills that are related to a missing one. Informational only: they never count as proficiency."""
    out = {}
    related = nx.ancestors(GRAPH, skill) | nx.descendants(GRAPH, skill)
    for h in levels:
        if h in related:
            kind = "prerequisite of it" if h in nx.ancestors(GRAPH, skill) else "builds on it"
            out[h] = f"{h} ({kind})"
    svc = embeddings.get_service()
    if svc.available:
        try:
            from skill_matcher import SKILL_NAMES, skill_matrix
            m, idx = skill_matrix(), {n: i for i, n in enumerate(SKILL_NAMES)}
            for h in levels:
                sim = float(m[idx[h]] @ m[idx[skill]])
                if h != skill and h not in out and sim >= config.thresholds()["gap_related"]:
                    out[h] = f"{h} (semantic similarity {sim:.2f})"
        except embeddings.SemanticUnavailable:
            pass
    return list(out.values())[:3]


def recommended_additional(career, levels, need=None):
    """Optional extra skills that are NOT required by the career: semantically close to it, or required by other
    roles in the same domain. Each carries the evidence that produced it."""
    t = config.thresholds()
    levels = kb.levels_of(levels)
    need = need if need is not None else gap(career, levels)[0]
    skip = set(need) | {s for s, lv in levels.items() if lv == "Known"}
    out = []
    svc = embeddings.get_service()
    if svc.available:
        try:
            from skill_matcher import SKILL_NAMES, skill_matrix
            c = CAREERS[career]
            text = f'{career}. {c["domain"]}. Interests: {c["interests"]}. Key skills: {", ".join(c["skills"])}.'
            sims = skill_matrix() @ svc.encode([text])[0]
            for i in sims.argsort()[::-1]:
                if SKILL_NAMES[i] not in skip and sims[i] >= t["additional_skill"]:
                    out.append({"skill": SKILL_NAMES[i], "source": "semantic", "score": round(float(sims[i]), 3),
                                "reason": f"Semantically close to the {career} profile (similarity {sims[i]:.2f})."})
        except embeddings.SemanticUnavailable:
            pass
    peers = {}
    for role, c in CAREERS.items():
        if role != career and c["domain"] == CAREERS[career]["domain"]:
            for s in c["skills"]:
                if s not in skip:
                    peers.setdefault(s, []).append(role)
    for s, roles in sorted(peers.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if all(o["skill"] != s for o in out):
            out.append({"skill": s, "source": "domain peers", "score": None,
                        "reason": f'Required by {len(roles)} other {CAREERS[career]["domain"]} role(s): {", ".join(roles)}.'})
    out.sort(key=lambda o: (o["source"] != "semantic", -(o["score"] or 0)))
    return out[: t["max_additional"]]


def classify_gap(career, skills):
    """Four groups, based on the student's real proficiency levels - never on semantic similarity:
      acquired  : required skill marked Known
      partial   : required skill marked Partial
      missing   : required skill not held (core skills and the prerequisites they need)
      recommended_additional : optional extras (see recommended_additional)
    Each missing skill also lists related skills the student holds, clearly labelled as not equivalent."""
    levels = kb.levels_of(skills)
    need, _ = gap(career, levels)
    core = CAREERS[career]["skills"]
    row = lambda s: {"skill": s, "priority": priority(career, s), "hours": SKILLS[s]["hours"],
                     "required_as": "core skill" if s in core else "prerequisite"}
    order = lambda s: (-weight(career, s), s)
    acquired = [row(s) for s in sorted(need, key=order) if levels.get(s) == "Known"]
    partial = [row(s) for s in sorted(need, key=order) if levels.get(s) == "Partial"]
    missing = []
    for s in sorted(need, key=order):
        if s not in levels:
            missing.append({**row(s), "reason": explain_gap(career, s, None), "related_held": _related_held(s, levels)})
    for r in partial:
        r["reason"] = explain_gap(career, r["skill"], "Partial")
    return {"career": career, "acquired": acquired, "partial": partial, "missing": missing,
            "recommended_additional": recommended_additional(career, levels, need),
            "counts": {"acquired": len(acquired), "partial": len(partial), "missing": len(missing), "required": len(need)}}
