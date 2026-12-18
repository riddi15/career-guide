"""Tests for the AI/ML upgrade: semantic matching, caching, fallback, hybrid recommendation, explanations,
gap analysis, roadmap, comparison and database safety.

IMPORTANT: most semantic tests use `ConceptEncoder`, a tiny deterministic stand-in for MiniLM (words are mapped to
concept axes). It verifies OUR pipeline (thresholds, margins, direct-vs-suggested, caching, fallback, weights),
not the quality of MiniLM itself. The real model is exercised by `RealMiniLM` below, which is skipped
automatically when sentence-transformers or the model files are not available.
"""
import copy, math, os, re, sqlite3, tempfile, unittest
import numpy as np
os.environ.setdefault("CAREER_DB", os.path.join(tempfile.mkdtemp(), "ml.db"))
import config, core, embeddings, kb, analysis, recommender, skill_matcher
from data import CAREERS, SKILLS

CONCEPTS = {
    "web": "website websites web frontend react javascript html css browser component components ui page pages node".split(),
    "data": "data analysis analytics statistics sql dashboard dashboards charts chart visualization pandas numpy business".split(),
    "ml": "machine learning model models neural deep prediction ai nlp vision".split(),
    "security": "security hacking encryption cryptography threats siem penetration".split(),
    "cloud": "cloud docker deployment containers aws azure infrastructure terraform devops".split(),
    "mobile": "mobile android ios app apps kotlin swift flutter".split(),
    "embedded": "embedded hardware sensors microcontrollers electronics circuits arduino iot firmware".split(),
    "prog": "programming language code python java coding".split(),
    "orch": "orchestrating orchestration clusters scaling".split(),
}


def concept_encoder(texts):
    """Deterministic stand-in for MiniLM used only in tests."""
    out = np.full((len(texts), len(CONCEPTS) + 1), 0.0)
    out[:, -1] = 1e-3
    for i, t in enumerate(texts):
        for w in re.findall(r"[a-z]+", t.lower()):
            for j, words in enumerate(CONCEPTS.values()):
                out[i, j] += w in words
    return out


concept_encoder.name = "test-concept-encoder"


def fake_service(cache_dir=None):
    return embeddings.EmbeddingService(encoder=concept_encoder, cache_dir=cache_dir or tempfile.mkdtemp())


def unavailable_service():
    svc = embeddings.EmbeddingService(cache_dir=tempfile.mkdtemp())
    svc._attempted, svc._reason = True, "simulated: model files not found"
    return svc


class Base(unittest.TestCase):
    def setUp(self):
        self._cfg = copy.deepcopy(config.CONFIG)
        embeddings.set_service(fake_service())

    def tearDown(self):
        config.CONFIG.clear(); config.CONFIG.update(self._cfg)
        embeddings.set_service(None)


# ------------------------------------------------------------------ 1. semantic skill matching
class SemanticSkillMatching(Base):
    def test_example_direct_vs_suggested(self):
        r = skill_matcher.analyze_skills("Building websites using React")
        self.assertEqual([d["skill"] for d in r["direct"]], ["React"])
        sug = {s["skill"] for s in r["suggested"]}
        self.assertTrue({"JavaScript", "CSS", "HTML"} <= sug, sug)
        self.assertFalse(sug & {d["skill"] for d in r["direct"]})
        self.assertTrue(any(s["source"].startswith("semantic") for s in r["suggested"]))

    def test_suggestions_are_never_returned_as_extracted_skills(self):
        self.assertEqual(skill_matcher.extract_skills("Building websites using React")[0], ["React"])

    def test_semantic_direct_needs_high_score_and_margin(self):
        r = skill_matcher.analyze_skills("orchestration of clusters")
        self.assertEqual([(d["skill"], d["method"]) for d in r["direct"]], [("Kubernetes", "semantic")])
        ambiguous = skill_matcher.analyze_skills("creating pages for the browser")  # equally close to HTML/CSS/JS/React
        self.assertEqual(ambiguous["direct"], [])
        self.assertTrue(ambiguous["suggested"])

    def test_thresholds_are_configurable(self):
        config.CONFIG["thresholds"]["semantic_direct"] = 1.01
        self.assertEqual(skill_matcher.analyze_skills("orchestration of clusters")["direct"], [])
        config.CONFIG["thresholds"]["semantic_suggest"] = 1.01
        r = skill_matcher.analyze_skills("orchestration of clusters", suggest=True)
        self.assertFalse([s for s in r["suggested"] if s["source"] == "semantic"])

    def test_sentences_never_become_direct_semantically(self):
        r = skill_matcher.analyze_skills("orchestration of clusters for many different big applications today")
        self.assertEqual(r["direct"], [])

    def test_spelling_mistakes_and_aliases(self):
        found, unknown = skill_matcher.extract_skills("pyhton, reactjs, k8s, javscript, mysql, c++, tensorflow")
        self.assertEqual(found, ["Python", "React", "Kubernetes", "JavaScript", "SQL", "C++"])
        self.assertEqual(unknown, ["tensorflow"])

    def test_no_false_fuzzy_matches(self):
        self.assertEqual(skill_matcher.extract_skills("java")[0], ["Java"])          # not JavaScript
        self.assertEqual(skill_matcher.extract_skills("ml")[0], ["Machine Learning"])  # not MLOps
        self.assertEqual(skill_matcher.extract_skills("xyz")[0], [])

    def test_unavailable_model_falls_back_gracefully(self):
        embeddings.set_service(unavailable_service())
        r = skill_matcher.analyze_skills("Building websites using React")
        self.assertFalse(r["semantic_available"])
        self.assertEqual([d["skill"] for d in r["direct"]], ["React"])
        self.assertTrue(r["suggested"] and all(s["source"] == "prerequisite" for s in r["suggested"]))
        self.assertEqual(skill_matcher.semantic_candidates("anything"), [])
        self.assertEqual(core.semantic_match("anything"), [])
        self.assertFalse(core.warmup())
        self.assertIn("simulated", core.semantic_status()["reason"])

    def test_encoder_failure_at_runtime_is_contained(self):
        def boom(texts):
            raise RuntimeError("out of memory")
        embeddings.set_service(embeddings.EmbeddingService(encoder=boom, cache_dir=tempfile.mkdtemp()))
        self.assertEqual(skill_matcher.extract_skills("JS, pyhton")[0], ["JavaScript", "Python"])
        self.assertFalse(embeddings.get_service().status()["available"])

    def test_embedding_vectors_are_unit_length(self):
        m = skill_matcher.skill_matrix()
        self.assertEqual(m.shape[0], len(SKILLS))
        self.assertTrue(np.allclose(np.linalg.norm(m, axis=1), 1.0))


# ------------------------------------------------------------------ 8. caching
class Caching(Base):
    def test_corpus_cached_in_memory_and_on_disk(self):
        d = tempfile.mkdtemp()
        a = fake_service(d)
        texts = ["alpha web", "beta data", "gamma ml"]
        m1 = a.corpus("t", texts); m2 = a.corpus("t", texts)
        self.assertIs(m1, m2)
        self.assertEqual((a.stats["corpus_computed"], a.stats["corpus_memory_hits"]), (1, 1))
        b = fake_service(d)                       # new process simulated: only the disk cache exists
        m3 = b.corpus("t", texts)
        self.assertEqual((b.stats["corpus_disk_hits"], b.stats["texts_encoded"]), (1, 0))
        self.assertTrue(np.allclose(m1, m3))
        b.corpus("t", texts + ["delta"])          # changed content -> recomputed, never stale
        self.assertEqual(b.stats["corpus_computed"], 1)
        self.assertEqual(len([f for f in os.listdir(d) if f.startswith("t_")]), 1)  # old file replaced

    def test_corrupt_cache_file_is_recomputed(self):
        d = tempfile.mkdtemp()
        a = fake_service(d); a.corpus("t", ["x web"])
        for f in os.listdir(d):
            with open(os.path.join(d, f), "wb") as fh:
                fh.write(b"garbage")
        b = fake_service(d)
        self.assertEqual(b.corpus("t", ["x web"]).shape[0], 1)
        self.assertEqual(b.stats["corpus_computed"], 1)

    def test_repeated_phrases_are_encoded_once(self):
        svc = embeddings.get_service()
        svc.encode(["react web"]); svc.encode(["react web", "react web"])
        self.assertEqual(svc.stats["texts_encoded"], 1)
        self.assertGreaterEqual(svc.stats["memory_hits"], 1)

    def test_skill_and_career_matrices_reused_across_calls(self):
        skill_matcher.analyze_skills("web"); skill_matcher.analyze_skills("data")
        recommender.recommend_detailed("web", {}, 10); recommender.recommend_detailed("data", {}, 10)
        s = embeddings.get_service().stats
        self.assertEqual(s["corpus_computed"], 2)  # skills + careers, once each


# ------------------------------------------------------------------ 2/3. hybrid recommendation + explanations
PROFILES = {
    "frontend": ("websites design web", {"JavaScript": "Known", "HTML": "Known", "CSS": "Known", "React": "Partial"}, "Frontend Developer"),
    "data": ("data charts business reports", {"SQL": "Known", "Data Analysis": "Known", "Statistics": "Partial"}, "Data Analyst"),
    "hardware": ("hardware sensors smart devices", {"Electronics": "Known", "C Programming": "Partial"}, None),
    "security": ("security hacking testing", {"Networking": "Known", "Linux": "Known", "Security Fundamentals": "Partial"}, None),
    "mobile": ("mobile apps phone android", {"Kotlin": "Known"}, "Android Developer"),
}


class HybridRecommendation(Base):
    def both_modes(self):
        for name, svc in (("semantic", fake_service()), ("lexical-only", unavailable_service())):
            embeddings.set_service(svc)
            yield name

    def test_profiles_rank_sensibly_in_both_modes(self):
        for mode in self.both_modes():
            for name, (interests, levels, expected) in PROFILES.items():
                top3 = [d["role"] for d in recommender.recommend_detailed(interests, levels, 10, top=3)]
                if expected:
                    self.assertIn(expected, top3, f"{mode}/{name}: {top3}")
            top = recommender.recommend_detailed(*PROFILES["hardware"][:2], 10, top=3)
            self.assertTrue({d["domain"] for d in top} == {"IoT and Embedded Systems"} or top[0]["domain"] == "IoT and Embedded Systems", mode)
            top = recommender.recommend_detailed(*PROFILES["security"][:2], 10, top=3)
            self.assertEqual(top[0]["domain"], "Cybersecurity", mode)

    def test_score_is_exactly_the_documented_formula(self):
        for mode in self.both_modes():
            for interests, levels, _ in PROFILES.values():
                for d in recommender.recommend_detailed(interests, levels, 10, top=21):
                    self.assertAlmostEqual(sum(p["points"] for p in d["components"]), d["base_score"], places=6)
                    self.assertAlmostEqual(sum(p["weight"] for p in d["components"]), 1.0, places=9)
                    self.assertAlmostEqual(d["score"], round(min(100, d["base_score"] * d["multiplier"]), 1), places=6)
                    self.assertTrue(all(0 <= p["value"] <= 1 for p in d["components"]))

    def test_weights_are_renormalised_when_semantic_is_unavailable(self):
        embeddings.set_service(unavailable_service())
        d = recommender.recommend_detailed("web", {}, 10, top=1)[0]
        self.assertEqual({p["key"] for p in d["components"]}, {"tfidf", "student_skills", "interests", "required_skills"})
        self.assertFalse(d["semantic_used"])
        self.assertTrue(any("Semantic similarity was not used" in b for b in d["summary"]))

    def test_weights_are_configurable(self):
        config.CONFIG["weights"] = {"tfidf": 0, "semantic": 0, "student_skills": 0, "interests": 0, "required_skills": 1}
        levels = PROFILES["frontend"][1]
        for d in recommender.recommend_detailed("anything", levels, 10, top=21):
            self.assertAlmostEqual(d["score"], round(100 * d["coverage"] * d["multiplier"], 1), places=6)
        self.assertEqual(recommender.recommend_detailed("anything", levels, 10, top=1)[0]["role"], "Frontend Developer")

    def test_scores_change_with_input_and_are_deterministic(self):
        a = recommender.recommend_detailed("data", {"SQL": "Known"}, 10, top=21)
        b = recommender.recommend_detailed("data", {"SQL": "Known"}, 10, top=21)
        c = recommender.recommend_detailed("data", {"SQL": "Known", "Python": "Known"}, 10, top=21)
        self.assertEqual([(d["role"], d["score"]) for d in a], [(d["role"], d["score"]) for d in b])
        self.assertNotEqual([d["score"] for d in a], [d["score"] for d in c])

    def test_explanations_match_the_calculation(self):
        interests, levels, _ = PROFILES["data"]
        for d in recommender.recommend_detailed(interests, levels, 10, top=21):
            held = {m["skill"] for m in d["matched_skills"]}
            self.assertEqual(held, {s for s in CAREERS[d["role"]]["skills"] if s in levels})
            self.assertFalse(set(d["required_missing"]) & set(levels))
            self.assertEqual(set(d["required_partial"]), {s for s in CAREERS[d["role"]]["skills"] if levels.get(s) == "Partial"})
            text = " ".join(d["summary"])
            for m in d["matched_skills"]:
                self.assertIn(f'{m["skill"]}: you are', text)
            for s in levels:                         # a held skill must never be listed as missing
                self.assertNotIn(s, d["required_missing"])
            self.assertIn(f'{d["coverage"] * 100:.0f}%', text)
            self.assertEqual(sorted(d["matched_interests"]), sorted(set(d["matched_interests"])))
            kw = set(CAREERS[d["role"]]["interests"].split())
            self.assertTrue(set(d["matched_interests"]) <= kw)

    def test_beginner_and_low_hours_rules_are_reported(self):
        d = recommender.recommend_detailed("web", {}, 5, top=1)[0]
        self.assertEqual({a["label"] for a in d["adjustments"]}, {"Limited study time", "Beginner friendliness"})
        self.assertAlmostEqual(d["multiplier"], math.prod(a["factor"] for a in d["adjustments"]))
        self.assertTrue(any("multiplied by" in b for b in d["summary"]))

    def test_backward_compatible_recommend(self):
        r = core.recommend("hardware sensors smart devices", [], 10)
        self.assertEqual(r[0][0], "IoT Developer")
        self.assertEqual(len(r[0]), 3)
        self.assertTrue(r[0][2].startswith("Interests matched:"))

    def test_career_preference_is_used_and_reported(self):
        d = recommender.recommend_detailed("", {}, 10, top=21, preference="I want to become a Data Scientist")
        ds = next(x for x in d if x["role"] == "Data Scientist")
        self.assertTrue(ds["preference_hit"])
        self.assertTrue(any("career preference" in b for b in ds["summary"]))


# ------------------------------------------------------------------ 4. gap analysis
class GapAnalysis(Base):
    LEVELS = {"JavaScript": "Known", "CSS": "Partial", "Statistics": "Known"}

    def test_four_groups_partition_the_requirements(self):
        for role in CAREERS:
            cg = analysis.classify_gap(role, self.LEVELS)
            need, _ = analysis.gap(role, self.LEVELS)
            groups = [{r["skill"] for r in cg[k]} for k in ("acquired", "partial", "missing")]
            self.assertEqual(set().union(*groups), need)
            self.assertEqual(sum(len(g) for g in groups), len(need))
            extra = {r["skill"] for r in cg["recommended_additional"]}
            self.assertFalse(extra & need)
            self.assertFalse(extra & {s for s, lv in self.LEVELS.items() if lv == "Known"})

    def test_levels_come_from_the_student_not_from_similarity(self):
        cg = analysis.classify_gap("Frontend Developer", self.LEVELS)
        self.assertEqual({r["skill"] for r in cg["acquired"]}, {"JavaScript"})
        self.assertEqual({r["skill"] for r in cg["partial"]}, {"CSS"})
        self.assertIn("React", {r["skill"] for r in cg["missing"]})

    def test_related_skill_is_shown_but_never_counts_as_proficiency(self):
        levels = {"Statistics": "Known"}                      # semantically/graph related to Machine Learning
        cg = analysis.classify_gap("Machine Learning Engineer", levels)
        ml = next(r for r in cg["missing"] if r["skill"] == "Machine Learning")
        self.assertTrue(any("Statistics" in x for x in ml["related_held"]))
        self.assertNotIn("Machine Learning", {r["skill"] for r in cg["acquired"]})
        self.assertEqual({r["skill"] for r in cg["acquired"]} - {"Statistics"}, set())

    def test_additional_skills_have_evidence_and_work_without_model(self):
        for svc in (fake_service(), unavailable_service()):
            embeddings.set_service(svc)
            cg = analysis.classify_gap("Data Analyst", {})
            self.assertTrue(cg["recommended_additional"])
            for r in cg["recommended_additional"]:
                self.assertTrue(r["reason"] and r["source"] in ("semantic", "domain peers"))
        self.assertTrue(all(r["source"] == "domain peers" for r in cg["recommended_additional"]))

    def test_original_gap_function_unchanged(self):
        need, missing = core.gap("Frontend Developer", {"JavaScript": "Known", "React": "Partial", "CSS": "Known"})
        self.assertNotIn("Programming Fundamentals", need)
        self.assertEqual(missing, ["Git", "HTML", "React"])


# ------------------------------------------------------------------ 5. roadmap
class Roadmap(Base):
    PROFILES = [{}, {"Python": "Known"}, {"HTML": "Known", "CSS": "Partial", "Git": "Known"}, {"Linux": "Known", "Docker": "Partial"}]

    def test_prerequisites_always_come_first_and_mastered_skills_are_excluded(self):
        for levels in self.PROFILES:
            for role in CAREERS:
                plan = analysis.roadmap(role, levels, 10)
                order = [p["skill"] for p in plan]
                self.assertEqual(len(order), len(set(order)))
                for i, s in enumerate(order):
                    self.assertFalse((set(SKILLS[s]["prereq"]) & set(order)) - set(order[:i]), (role, s))
                self.assertFalse({s for s, lv in levels.items() if lv == "Known"} & set(order))

    def test_foundations_before_dependents_and_partial_costs_half(self):
        plan = analysis.roadmap("Machine Learning Engineer", {}, 10)
        order = [p["skill"] for p in plan]
        self.assertLess(order.index("Statistics"), order.index("Machine Learning"))
        self.assertLess(order.index("Python"), order.index("Deep Learning"))
        part = {p["skill"]: p for p in analysis.roadmap("Frontend Developer", {"React": "Partial"}, 10)}
        self.assertEqual(part["React"]["hours"], SKILLS["React"]["hours"] * 0.5)

    def test_weekly_hours_change_the_schedule_not_the_content(self):
        a, b = analysis.roadmap("Backend Developer", {}, 5), analysis.roadmap("Backend Developer", {}, 20)
        self.assertEqual([p["skill"] for p in a], [p["skill"] for p in b])
        self.assertGreater(a[-1]["end"], b[-1]["end"])
        self.assertEqual(a[-1]["end"], math.ceil(sum(p["hours"] for p in a) / 5))

    def test_recalculation_when_career_changes_and_versions_are_stored(self):
        core.init_db(); core.register("R", "r@x.com", "password1")
        levels = {"Python": "Known"}
        v1 = core.set_target("r@x.com", "Frontend Developer", levels, 10)
        v2 = core.set_target("r@x.com", "Data Analyst", levels, 10)
        self.assertEqual((v1, v2), (1, 2))
        self.assertEqual(core.get_target("r@x.com"), "Data Analyst")
        a = {p["skill"] for p in analysis.roadmap("Frontend Developer", levels, 10)}
        b = {p["skill"] for p in analysis.roadmap("Data Analyst", levels, 10)}
        self.assertNotEqual(a, b)
        stored = core.run("SELECT standard_name FROM roadmap_activity JOIN skill USING(skill_id) JOIN roadmap USING(roadmap_id) "
                          "WHERE version=2 AND student_id=(SELECT student_id FROM student WHERE email='r@x.com')")
        self.assertEqual({r[0] for r in stored}, b)

    def test_progress_tracking(self):
        levels = {"JavaScript": "Known", "CSS": "Partial"}
        pr = analysis.roadmap_progress("Frontend Developer", levels, 10)
        need, _ = analysis.gap("Frontend Developer", levels)
        self.assertEqual(set(pr["completed"]) | set(pr["in_progress"]) | set(pr["pending"]), need)
        self.assertEqual(pr["completed"], ["JavaScript"])
        plan = analysis.roadmap("Frontend Developer", levels, 10)
        self.assertAlmostEqual(pr["hours_remaining"], sum(p["hours"] for p in plan))
        self.assertEqual(analysis.roadmap_progress("Frontend Developer", {s: "Known" for s in need}, 10)["percent_by_hours"], 100.0)


# ------------------------------------------------------------------ 6. comparison
class Comparison(Base):
    def test_comparison_uses_real_calculations(self):
        levels = {"Python": "Known", "SQL": "Known", "Statistics": "Partial"}
        roles = ["Data Analyst", "Data Scientist", "Backend Developer"]
        cmp = recommender.compare_careers(roles, levels, 10, interests="data")
        self.assertEqual([c["role"] for c in cmp["careers"]], roles)
        scores = {d["role"]: d["score"] for d in recommender.recommend_detailed("data", levels, 10, top=21)}
        for c in cmp["careers"]:
            plan = analysis.roadmap(c["role"], levels, 10)
            self.assertEqual(c["match"], scores[c["role"]])
            self.assertEqual(c["sequence"], [p["skill"] for p in plan])
            self.assertAlmostEqual(c["hours"], round(sum(p["hours"] for p in plan), 1))
            self.assertTrue(set(c["acquired"]).isdisjoint(c["missing"]))
            self.assertEqual({s for s, _ in c["requirements"]}, set(CAREERS[c["role"]]["skills"]))
        todo = [set(c["missing"]) | set(c["partial"]) for c in cmp["careers"]]
        self.assertEqual(set(cmp["shared_to_learn"]), set.intersection(*todo))
        for c, t in zip(cmp["careers"], todo):
            others = set.union(*(o for o in todo if o is not t))
            self.assertEqual(set(cmp["unique_to_learn"][c["role"]]), t - others)

    def test_two_identical_profiles_two_careers(self):
        cmp = recommender.compare_careers(["Frontend Developer", "Full Stack Developer"], {}, 10)
        self.assertIn("HTML", cmp["shared_to_learn"])
        self.assertIn("Node.js", cmp["unique_to_learn"]["Full Stack Developer"])


# ------------------------------------------------------------------ 10. database safety
class DatabaseSafety(Base):
    def snapshot(self):
        tables = [r[0] for r in core.run("SELECT name FROM sqlite_master WHERE type='table'")]
        return {t: sorted(map(str, core.run(f"SELECT * FROM {t}"))) for t in tables}

    def test_existing_records_survive_init_and_all_ml_calls(self):
        path = os.path.join(tempfile.mkdtemp(), "keep.db")
        core.DB, saved = path, core.DB
        try:
            core.init_db(); core.register("K", "k@x.com", "password1")
            core.save_profile("k@x.com", interests="web", weekly_hours=7)
            for s, lv in {"JavaScript": "Known", "CSS": "Partial"}.items():
                core.set_skill("k@x.com", s, lv)
            core.set_target("k@x.com", "Frontend Developer", core.get_skills("k@x.com"), 7)
            core.log_progress("k@x.com", "CSS", "In Progress")
            before = self.snapshot()
            core.init_db()
            lv = core.get_skills("k@x.com")
            core.recommend_detailed("web", lv, 7); core.classify_gap("Frontend Developer", lv)
            core.compare_careers(["Frontend Developer", "Data Analyst"], lv, 7); core.analyze_skills("react, node")
            self.assertEqual(self.snapshot(), before)
            self.assertEqual(core.run("PRAGMA foreign_key_check"), [])
        finally:
            core.DB = saved


# ------------------------------------------------------------------ real model (skipped unless installed)
def _real_model():
    try:
        svc = embeddings.EmbeddingService()
        return svc if svc.available else None
    except Exception:
        return None


class RealMiniLM(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        embeddings.set_service(None)
        cls.svc = _real_model()
        if cls.svc is None:
            raise unittest.SkipTest("sentence-transformers / all-MiniLM-L6-v2 not available in this environment")
        embeddings.set_service(cls.svc)

    @classmethod
    def tearDownClass(cls):
        embeddings.set_service(None)

    def test_dimension_and_norm(self):
        v = self.svc.encode(["Building websites using React"])
        self.assertEqual(v.shape, (1, 384))
        self.assertAlmostEqual(float(np.linalg.norm(v[0])), 1.0, places=4)

    def test_react_example_with_real_model(self):
        r = skill_matcher.analyze_skills("Building websites using React")
        self.assertEqual([d["skill"] for d in r["direct"]], ["React"])
        self.assertTrue({"JavaScript", "CSS", "HTML"} & {s["skill"] for s in r["suggested"]})

    def test_related_phrase_ranks_web_skills_first(self):
        top = [s for s, _ in skill_matcher.semantic_candidates("creating interactive web pages", 5)]
        self.assertTrue({"JavaScript", "HTML", "CSS", "React"} & set(top[:3]), top)


if __name__ == "__main__":
    unittest.main()
