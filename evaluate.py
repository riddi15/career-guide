"""Testing-plan metrics. Replace the samples with your own annotated data before reporting.
Run `python evaluate.py`. The semantic section is skipped automatically if MiniLM is not available."""
import core
SKILL_SAMPLES = [("JS, ML", {"JavaScript", "Machine Learning"}), ("ReactJS and k8s", {"React", "Kubernetes"})]
CAREER_SAMPLES = [("websites design", [], "Frontend Developer"), ("hardware sensors", [], "IoT Developer")]
tp = fp = fn = 0
for text, expected in SKILL_SAMPLES:
    got = set(core.extract_skills(text)[0])
    tp, fp, fn = tp + len(got & expected), fp + len(got - expected), fn + len(expected - got)
p, r = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
print(f"Extraction precision {p:.2f}, recall {r:.2f}, F1 {2 * p * r / max(p + r, 1e-9):.2f}")
hits = sum(e in [x[0] for x in core.recommend(i, s, 10, top=3)] for i, s, e in CAREER_SAMPLES)
print(f"Hit rate@3: {hits / len(CAREER_SAMPLES):.2f}")

top3 = [[x[0] for x in core.recommend(i, s, 10, top=3)] for i, s, _ in CAREER_SAMPLES]
print(f"Precision@3: {sum(e in t for t, (_, _, e) in zip(top3, CAREER_SAMPLES)) / (3 * len(top3)):.2f}")

GAP_SAMPLES = [("Frontend Developer", ["JavaScript", "CSS"], {"React", "HTML", "Git"})]  # hand-computed
ok = sum(set(core.gap(c, have)[1]) == want for c, have, want in GAP_SAMPLES)
print(f"Gap accuracy: {ok / len(GAP_SAMPLES):.2f}")

bad = 0
for role in core.CAREERS:
    order = [p["skill"] for p in core.roadmap(role, {}, 10)]
    bad += sum(bool(set(core.SKILLS[s]["prereq"]) - set(order[:i])) for i, s in enumerate(order))
print(f"Prerequisite order violations: {bad}")

cover = [{p["skill"] for p in core.roadmap(r, {}, 10)} == set(core.gap(r, [])[1]) for r in core.CAREERS]
print(f"Missing-skill coverage in roadmaps: {sum(cover) / len(cover):.2f}")

# ---- AI/ML upgrade: hybrid recommender, explanations, semantic skill matching ----
st = core.semantic_status()
core.warmup()
st = core.semantic_status()
print(f"\nSemantic engine: {'MiniLM active' if st['available'] else 'OFF (' + str(st['reason']) + ')'}")

PROFILE_SAMPLES = [("websites design web", {"JavaScript": "Known", "HTML": "Known", "CSS": "Known"}, "Frontend Developer"),
                   ("data charts business reports", {"SQL": "Known", "Data Analysis": "Known"}, "Data Analyst"),
                   ("hardware sensors smart devices", {"Electronics": "Known"}, "IoT Developer"),
                   ("mobile apps phone android", {"Kotlin": "Known"}, "Android Developer")]
hits1 = sum(core.recommend_detailed(i, s, 10, top=1)[0]["role"] == e for i, s, e in PROFILE_SAMPLES)
hits3 = sum(e in [d["role"] for d in core.recommend_detailed(i, s, 10, top=3)] for i, s, e in PROFILE_SAMPLES)
print(f"Hybrid recommender (placeholder samples): hit@1 {hits1 / len(PROFILE_SAMPLES):.2f}, hit@3 {hits3 / len(PROFILE_SAMPLES):.2f}")

d = core.recommend_detailed("data charts business reports", {"SQL": "Known", "Data Analysis": "Known"}, 10, top=1)[0]
print(f"Example explanation for {d['role']} ({d['score']}%):")
print("\n".join("  - " + b for b in d["summary"]))

r = core.analyze_skills("Building websites using React")
print("Direct:", [x["skill"] for x in r["direct"]], "| Suggested:", [(x["skill"], x["source"]) for x in r["suggested"]])
