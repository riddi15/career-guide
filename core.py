"""Database layer plus a stable facade over the AI modules.

Algorithms live in separate, UI-free modules:
  embeddings.py     MiniLM loading + embedding cache        skill_matcher.py  skill extraction (alias / fuzzy / semantic)
  recommender.py    hybrid recommendation + explanations    analysis.py       gap analysis, roadmap (NetworkX)
  config.py         thresholds and weights                  kb.py             prerequisite graph and shared helpers
The names below are re-exported so existing code (`core.recommend`, `core.gap`, ...) keeps working.
"""
import hashlib, hmac, os, sqlite3
from pathlib import Path
from urllib.parse import quote_plus
import config, embeddings, kb
from kb import GRAPH, ALIASES
from data import SKILLS, CAREERS
from skill_matcher import NLP, MATCHER, extract_skills, analyze_skills, semantic_candidates
from analysis import gap, weight, priority, explain_gap, transferable, roadmap, roadmap_progress, classify_gap
from recommender import recommend, recommend_detailed, compare_careers, weighted

DB = os.environ.get("CAREER_DB", str(Path(__file__).with_name("career_v2.db")))
DOCS = {"Python": "https://docs.python.org/3/tutorial/", "Git": "https://git-scm.com/doc",
        "JavaScript": "https://developer.mozilla.org/en-US/docs/Web/JavaScript", "HTML": "https://developer.mozilla.org/en-US/docs/Web/HTML",
        "CSS": "https://developer.mozilla.org/en-US/docs/Web/CSS", "React": "https://react.dev/learn",
        "Docker": "https://docs.docker.com/get-started/", "Kubernetes": "https://kubernetes.io/docs/home/",
        "Kotlin": "https://kotlinlang.org/docs/home.html", "Flutter": "https://docs.flutter.dev/"}

# ---------- database (tables follow the synopsis ER diagram) ----------
def run(sql, args=()):
    con = sqlite3.connect(DB)
    try:
        con.execute("PRAGMA foreign_keys=ON")
        with con:
            return con.execute(sql, args).fetchall()
    finally:
        con.close()

SCHEMA = [
 "student(student_id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password_hash TEXT)",
 "student_profile(profile_id INTEGER PRIMARY KEY, student_id INT UNIQUE REFERENCES student, branch TEXT, academic_year INT, interests TEXT, career_preference TEXT, weekly_hours INT, learning_pref TEXT)",
 "skill(skill_id INTEGER PRIMARY KEY, standard_name TEXT UNIQUE, aliases TEXT, category TEXT)",
 "student_skill(student_id INT REFERENCES student, skill_id INT REFERENCES skill, proficiency TEXT, PRIMARY KEY(student_id, skill_id))",
 "career(career_id INTEGER PRIMARY KEY, career_name TEXT UNIQUE, domain TEXT, description TEXT)",
 "career_skill_requirement(career_id INT REFERENCES career, skill_id INT REFERENCES skill, importance_weight INT, PRIMARY KEY(career_id, skill_id))",
 "skill_prerequisite(skill_id INT REFERENCES skill, prerequisite_skill_id INT REFERENCES skill, PRIMARY KEY(skill_id, prerequisite_skill_id))",
 "learning_resource(resource_id INTEGER PRIMARY KEY, skill_id INT REFERENCES skill, title TEXT, type TEXT, url TEXT, UNIQUE(skill_id, type))",
 "roadmap(roadmap_id INTEGER PRIMARY KEY, student_id INT REFERENCES student, career_id INT REFERENCES career, version INT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
 "roadmap_activity(activity_id INTEGER PRIMARY KEY, roadmap_id INT REFERENCES roadmap, skill_id INT REFERENCES skill, sequence_no INT)",
 "progress(progress_id INTEGER PRIMARY KEY, activity_id INT REFERENCES roadmap_activity, status TEXT, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)"]
SID = "(SELECT student_id FROM student WHERE email=?)"
KID = "(SELECT skill_id FROM skill WHERE standard_name=?)"
CID = "(SELECT career_id FROM career WHERE career_name=?)"

def init_db():
    for t in SCHEMA:
        run("CREATE TABLE IF NOT EXISTS " + t)
    for s, v in SKILLS.items():
        run("INSERT OR IGNORE INTO skill(standard_name, aliases) VALUES(?,?)", (s, ",".join(v["aliases"])))
        category = next((c["domain"] for c in CAREERS.values() if s in c["skills"]), "Foundation")
        run("UPDATE skill SET category=? WHERE standard_name=?", (category, s))
    for s, v in SKILLS.items():
        for p in v["prereq"]:
            run(f"INSERT OR IGNORE INTO skill_prerequisite VALUES({KID},{KID})", (s, p))
        for kind, url in seed_resources(s).items():
            run(f"INSERT OR IGNORE INTO learning_resource(skill_id, title, type, url) VALUES({KID},?,?,?)", (s, f"{s}: {kind}", kind, url))
    for r, c in CAREERS.items():
        run("INSERT OR IGNORE INTO career(career_name, domain, description) VALUES(?,?,?)", (r, c["domain"], c["interests"]))
        for i, s in enumerate(c["skills"]):
            run(f"INSERT OR IGNORE INTO career_skill_requirement VALUES({CID},{KID},?)", (r, s, len(c["skills"]) - i))
    _migrate_target_career()

def _migrate_target_career():
    """Older databases kept the target career in student_profile. The synopsis ER diagram keeps it in
    ROADMAP (career_id + version), so move it there and drop the extra column."""
    if "target_career" not in [r[1] for r in run("PRAGMA table_info(student_profile)")]:
        return
    for sid, career in run("SELECT student_id, target_career FROM student_profile WHERE target_career IS NOT NULL"):
        last = run("SELECT career_name, version FROM roadmap JOIN career USING(career_id) WHERE student_id=? ORDER BY roadmap_id DESC LIMIT 1", (sid,))
        if career in CAREERS and not (last and last[0][0] == career):
            run(f"INSERT INTO roadmap(student_id, career_id, version) VALUES(?,{CID},?)", (sid, career, (last[0][1] if last else 0) + 1))
    try:
        run("ALTER TABLE student_profile DROP COLUMN target_career")
    except sqlite3.OperationalError:  # very old SQLite: the unused column is harmless
        pass

def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000).hex()

def register(name, email, pw):
    if not name.strip() or "@" not in email or len(pw) < 8:
        return False
    salt = os.urandom(16)
    try:
        run("INSERT INTO student(name, email, password_hash) VALUES(?,?,?)", (name, email.lower(), salt.hex() + ":" + _hash(pw, salt)))
        return True
    except sqlite3.IntegrityError:
        return False

def login(email, pw):
    r = run("SELECT password_hash, name FROM student WHERE email=?", (email.lower(),))
    if not r:
        return None
    salt, digest = r[0][0].split(":")
    return r[0][1] if hmac.compare_digest(_hash(pw, bytes.fromhex(salt)), digest) else None

FIELDS = ["branch", "academic_year", "interests", "career_preference", "weekly_hours", "learning_pref"]

def get_profile(email):
    r = run(f"SELECT {','.join(FIELDS)} FROM student_profile WHERE student_id={SID}", (email,))
    return dict(zip(FIELDS, r[0] if r else ("CSE", 1, "", "", 10, "Video")))

def save_profile(email, **changes):
    v = {**get_profile(email), **changes}
    run(f"INSERT OR REPLACE INTO student_profile(student_id,{','.join(FIELDS)}) VALUES({SID},{','.join('?' * len(FIELDS))})", (email, *[v[f] for f in FIELDS]))

def get_skills(email):
    return dict(run(f"SELECT standard_name, proficiency FROM student_skill JOIN skill USING(skill_id) WHERE student_id={SID} AND verification_status IN ('Verified', 'Highly Proficient')", (email,)))

def set_skill(email, skill, level):
    if level is None:
        run(f"DELETE FROM student_skill WHERE student_id={SID} AND skill_id={KID}", (email, skill))
    else:
        run(f"INSERT OR REPLACE INTO student_skill VALUES({SID},{KID},?)", (email, skill, level))

def save_version(email, career, plan):
    """Store a new roadmap version only when the career or skill order changes."""
    last = run(f"SELECT roadmap_id, version, career_name FROM roadmap JOIN career USING(career_id) WHERE student_id={SID} ORDER BY roadmap_id DESC LIMIT 1", (email,))
    new = [p["skill"] for p in plan]
    if last and last[0][2] == career:
        old = run("SELECT standard_name FROM roadmap_activity JOIN skill USING(skill_id) WHERE roadmap_id=? ORDER BY sequence_no", (last[0][0],))
        if [x[0] for x in old] == new:
            return last[0][1]
    ver = last[0][1] + 1 if last else 1
    run(f"INSERT INTO roadmap(student_id, career_id, version) VALUES({SID},{CID},?)", (email, career, ver))
    rid = run(f"SELECT MAX(roadmap_id) FROM roadmap WHERE student_id={SID}", (email,))[0][0]
    for i, s in enumerate(new, 1):
        run(f"INSERT INTO roadmap_activity(roadmap_id, skill_id, sequence_no) VALUES(?,{KID},?)", (rid, s, i))
    return ver

def get_target(email):
    """The student's current career goal: the career of their latest roadmap version."""
    r = run(f"SELECT career_name FROM roadmap JOIN career USING(career_id) WHERE student_id={SID} ORDER BY roadmap_id DESC LIMIT 1", (email,))
    return r[0][0] if r else None

def set_target(email, career, levels, hours):
    """Choosing or changing the career goal starts a new roadmap version (dynamic recalculation)."""
    return save_version(email, career, roadmap(career, levels, hours))

def log_progress(email, skill, status):
    run(f"INSERT INTO progress(activity_id, status) SELECT MAX(activity_id), ? FROM roadmap_activity JOIN roadmap USING(roadmap_id) WHERE student_id={SID} AND skill_id={KID}", (status, email, skill))

# ---------- AI engine helpers ----------
def warmup():
    """Load MiniLM and build/load the skill and career embedding caches once. Returns True if semantic features are on."""
    import skill_matcher, recommender
    if not embeddings.get_service().warmup():
        return False
    try:
        skill_matcher.skill_matrix()
        recommender.career_matrix()
        return True
    except embeddings.SemanticUnavailable:
        return False


def semantic_status():
    return embeddings.get_service().status()


def semantic_match(phrase):
    """Kept for compatibility: the single skill a short phrase maps to semantically, or []."""
    t = config.thresholds()
    c = semantic_candidates(phrase)
    if c and c[0][1] >= t["semantic_direct"] and (len(c) < 2 or c[0][1] - c[1][1] >= t["semantic_margin"]):
        return [c[0][0]]
    return []


def resources(skill):
    return dict(run(f"SELECT type, url FROM learning_resource WHERE skill_id={KID}", (skill,)))

def seed_resources(skill):
    q = quote_plus(skill)
    return {"Video": f"https://www.youtube.com/results?search_query={q}+tutorial",
            "Documentation": DOCS.get(skill, f"https://www.google.com/search?q={q}+official+documentation"),
            "Course": f"https://www.coursera.org/search?query={q}"}


# ---------- evidence-based learning video progress ----------
def save_video_progress(email, skill, video_id, watched_seconds, duration_seconds, completed=False):
    """Persist accumulated playback time; completion requires >=90% watched time."""
    watched = max(0, int(watched_seconds or 0))
    duration = max(0, int(duration_seconds or 0))
    done = int(bool(completed) and duration > 0 and watched >= duration * 0.90)
    run("""CREATE TABLE IF NOT EXISTS learning_video_progress(
        email TEXT NOT NULL, skill TEXT NOT NULL, video_id TEXT NOT NULL,
        watched_seconds INTEGER NOT NULL DEFAULT 0, duration_seconds INTEGER NOT NULL DEFAULT 0,
        completed INTEGER NOT NULL DEFAULT 0, updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(email, skill, video_id))""")
    run("""INSERT INTO learning_video_progress(email,skill,video_id,watched_seconds,duration_seconds,completed)
        VALUES(?,?,?,?,?,?)
        ON CONFLICT(email,skill,video_id) DO UPDATE SET
        watched_seconds=MAX(learning_video_progress.watched_seconds,excluded.watched_seconds),
        duration_seconds=MAX(learning_video_progress.duration_seconds,excluded.duration_seconds),
        completed=MAX(learning_video_progress.completed,excluded.completed),
        updated_at=CURRENT_TIMESTAMP""",
        (email, skill, video_id, watched, duration, done))

def video_progress(email, skill, video_id):
    run("""CREATE TABLE IF NOT EXISTS learning_video_progress(
        email TEXT NOT NULL, skill TEXT NOT NULL, video_id TEXT NOT NULL,
        watched_seconds INTEGER NOT NULL DEFAULT 0, duration_seconds INTEGER NOT NULL DEFAULT 0,
        completed INTEGER NOT NULL DEFAULT 0, updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(email, skill, video_id))""")
    rows = run("SELECT watched_seconds,duration_seconds,completed FROM learning_video_progress WHERE email=? AND skill=? AND video_id=?",
               (email, skill, video_id))
    return {"watched_seconds": rows[0][0], "duration_seconds": rows[0][1], "completed": bool(rows[0][2])} if rows else {"watched_seconds": 0, "duration_seconds": 0, "completed": False}

def skill_video_progress(email, skill, video_ids):
    if not video_ids:
        return {"completed": 0, "total": 0, "percent": 0}
    marks = ",".join("?" for _ in video_ids)
    rows = run(f"SELECT COUNT(*),COALESCE(SUM(completed),0) FROM learning_video_progress WHERE email=? AND skill=? AND video_id IN ({marks})",
               (email, skill, *video_ids))
    total_done = int(rows[0][1] or 0)
    return {"completed": total_done, "total": len(video_ids), "percent": round(100*total_done/len(video_ids))}
