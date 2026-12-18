import math, os, sqlite3, tempfile, unittest
from pathlib import Path
os.environ["CAREER_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
import core
from data import CAREERS, SKILLS

class Tests(unittest.TestCase):
    def test_data(self):
        self.assertEqual((len(CAREERS), len({c["domain"] for c in CAREERS.values()})), (21, 7))
        names = {s for c in CAREERS.values() for s in c["skills"]} | {p for v in SKILLS.values() for p in v["prereq"]}
        self.assertLessEqual(names, set(SKILLS))
    def test_nlp(self):
        self.assertEqual(core.extract_skills("JS, ML, pyhton, C++")[0], ["JavaScript", "Machine Learning", "Python", "C++"])
    def test_order(self):
        for role in CAREERS:
            order = [p["skill"] for p in core.roadmap(role, {}, 10)]
            for i, s in enumerate(order):
                self.assertFalse(set(SKILLS[s]["prereq"]) - set(order[:i]))
    def test_login(self):
        core.init_db()
        self.assertTrue(core.register("A", "a@b.com", "password1"))
        self.assertEqual(core.login("a@b.com", "password1"), "A")
        self.assertIsNone(core.login("a@b.com", "wrong"))
    def test_versions(self):
        core.init_db()
        core.register("V", "v@x.com", "password1")
        plan = core.roadmap("Data Analyst", {}, 10)
        self.assertEqual([core.save_version("v@x.com", "Data Analyst", plan) for _ in range(2)], [1, 1])
        self.assertEqual(core.save_version("v@x.com", "Data Analyst", plan[1:]), 2)

    def test_recommend(self):
        self.assertEqual(core.recommend("hardware sensors smart devices", [], 10)[0][0], "IoT Developer")

    def test_gap(self):
        need, missing = core.gap("Frontend Developer", {"JavaScript": "Known", "React": "Partial", "CSS": "Known"})
        self.assertNotIn("Programming Fundamentals", need)
        self.assertIn("React", missing)
        self.assertEqual(core.priority("Frontend Developer", "Programming Fundamentals"), "High")

    def test_database(self):
        core.init_db()
        with self.assertRaises(core.sqlite3.IntegrityError):
            core.run("INSERT INTO student_skill VALUES(999, 999, 'Known')")
        self.assertEqual(len(core.resources("Python")), 3)

    def test_target_career_lives_in_roadmap(self):
        core.init_db()
        core.register("T", "t@x.com", "password1")
        self.assertIsNone(core.get_target("t@x.com"))
        core.set_target("t@x.com", "Data Analyst", {}, 10)
        core.set_target("t@x.com", "Backend Developer", {"Python": "Known"}, 10)
        self.assertEqual(core.get_target("t@x.com"), "Backend Developer")
        self.assertNotIn("target_career", [r[1] for r in core.run("PRAGMA table_info(student_profile)")])

    def test_roadmap_fits_weekly_hours(self):
        for hours in (5, 10, 20):
            for role in CAREERS:
                plan = core.roadmap(role, {}, hours)
                self.assertEqual(plan[-1]["end"], math.ceil(sum(p["hours"] for p in plan) / hours))
                self.assertTrue(all(b["start"] >= a["end"] for a, b in zip(plan, plan[1:])))

    def test_recalculation_after_progress(self):
        before = {p["skill"] for p in core.roadmap("Frontend Developer", {}, 10)}
        after = {p["skill"] for p in core.roadmap("Frontend Developer", {"HTML": "Known", "CSS": "Known"}, 10)}
        self.assertEqual(before - after, {"HTML", "CSS"})
        self.assertEqual(core.transferable("Full Stack Developer", {"HTML": "Known", "Git": "Known"}), ["Git", "HTML"])

    def test_no_orphan_or_duplicate_records(self):
        core.init_db()
        self.assertEqual(core.run("PRAGMA foreign_key_check"), [])
        self.assertEqual(core.run("SELECT COUNT(*) FROM (SELECT skill_id, prerequisite_skill_id FROM skill_prerequisite GROUP BY 1,2 HAVING COUNT(*)>1)")[0][0], 0)
        self.assertEqual(core.run("SELECT COUNT(*) FROM career")[0][0], 21)

    def test_old_database_is_migrated(self):
        old = os.path.join(tempfile.mkdtemp(), "old.db")
        con = sqlite3.connect(old)
        con.executescript("CREATE TABLE student(student_id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password_hash TEXT);"
                          "CREATE TABLE student_profile(profile_id INTEGER PRIMARY KEY, student_id INT UNIQUE, branch TEXT, academic_year INT, interests TEXT, career_preference TEXT, weekly_hours INT, learning_pref TEXT, target_career TEXT);"
                          "INSERT INTO student VALUES(1,'O','o@x.com','x:y'); INSERT INTO student_profile VALUES(1,1,'CSE',3,'','',10,'Video','Data Engineer');")
        con.commit(); con.close()
        core.DB, saved = old, core.DB
        try:
            core.init_db()
            self.assertEqual(core.get_target("o@x.com"), "Data Engineer")
            self.assertEqual(core.get_profile("o@x.com")["weekly_hours"], 10)
        finally:
            core.DB = saved


class AppFlow(unittest.TestCase):
    """Functional / UI test: every page, beginner mode, skill entry, target selection and progress changes."""
    def test_pages_and_progress(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=60).run()
        at.radio[0].set_value("Register").run()
        at.text_input[0].set_value("U"); at.text_input[1].set_value("u@x.com"); at.text_input[2].set_value("password1")
        [b for b in at.button if b.label == "Register"][0].click().run()
        self.assertIn("email", at.session_state)
        go = lambda page: at.sidebar.radio[0].set_value(page).run()
        for page in ("Dashboard", "My Profile", "My Skills", "Career Recommendations", "Skill Gap Analysis", "Learning Roadmap", "Progress Tracker", "Career Comparison"):
            go(page); self.assertFalse(at.exception, page)
        go("My Skills")
        at.text_area[0].set_value("JS, pyhton, html").run()
        [b for b in at.button if b.label == "Add skills"][0].click().run()
        # only skills the text names are saved; related-skill suggestions wait for the student to confirm them
        self.assertEqual(set(core.get_skills("u@x.com")), {"JavaScript", "Python", "HTML"})
        go("Career Recommendations")
        at.selectbox[0].set_value("Frontend Developer").run()
        [b for b in at.button if b.label == "Set as my target"][0].click().run()
        go("Learning Roadmap"); self.assertFalse(at.exception)
        at.selectbox(key="st_CSS").set_value("Completed").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state.email, "u@x.com")
        go("Progress Tracker")
        at.selectbox(key="done_CSS").set_value("In Progress").run()  # Completed can be moved back
        self.assertFalse(at.exception)
        self.assertEqual(core.get_skills("u@x.com").get("CSS"), "Partial")
        go("Skill Gap Analysis"); self.assertFalse(at.exception)
        go("Career Comparison")
        at.multiselect[0].set_value(["Frontend Developer", "Data Analyst", "Backend Developer"]).run()
        self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main()
