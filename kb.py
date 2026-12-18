"""Shared knowledge base: the prerequisite graph, alias table and small helpers used by every AI module.
Contains no UI and no database code."""
import networkx as nx
import config
from data import SKILLS, CAREERS

GRAPH = nx.DiGraph([(p, s) for s, v in SKILLS.items() for p in v["prereq"]])  # edge: prerequisite -> skill
GRAPH.add_nodes_from(SKILLS)
ALIASES = {a.lower(): n for n, v in SKILLS.items() for a in [n, *v["aliases"]]}


def levels_of(skills):
    """Accept {skill: 'Known'|'Partial'} or a plain list (all treated as Known)."""
    return dict(skills) if isinstance(skills, dict) else dict.fromkeys(skills or [], "Known")


def credit(level):
    """How much a skill level counts: Known = 1, Partial = config partial_credit, otherwise 0."""
    return {"Known": 1.0, "Partial": float(config.CONFIG["partial_credit"])}.get(level, 0.0)


def importance(role):
    """Importance weight of each core skill (first listed = highest). Same values stored in career_skill_requirement."""
    core = CAREERS[role]["skills"]
    return {s: len(core) - i for i, s in enumerate(core)}


def closure(role):
    """Core skills of a career plus every prerequisite (direct and indirect)."""
    out = set(CAREERS[role]["skills"])
    for s in list(out):
        out |= nx.ancestors(GRAPH, s)
    return out
