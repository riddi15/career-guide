"""Persistent skill verification assessments for CareerGuide.

Question sets are skill-aware, assessments are immutable history records, and the
20-minute deadline is enforced server-side (not by a browser-only countdown).
Theoretical scoring is deterministic and rubric-based; it is deliberately labelled
as automated feedback rather than a human grade.
"""
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

LIMIT_SECONDS = 20 * 60
LEVELS = [(40, "Basic"), (60, "Intermediate"), (80, "Advanced")]
VERIFICATION = [(40, "Basic Knowledge"), (60, "Verified"), (80, "Highly Proficient")]
BANK = {
 "python": [
  ("What is the result of type(3.0).__name__?", ["int", "float", "str", "bool"], 1, "Python numeric types"),
  ("Which collection preserves insertion order and allows duplicate values?", ["set", "list", "dict keys", "frozenset"], 1, "Python collections"),
  ("What does a function return when it has no return statement?", ["0", "False", "None", "An empty string"], 2, "Functions"),
  ("Which keyword handles an exception?", ["catch", "except", "error", "final"], 1, "Exception handling"),
  ("What is the output of len({'a': 1, 'b': 2})?", ["1", "2", "3", "Error"], 1, "Dictionaries"),
  ("Which statement iterates over items in a sequence?", ["for", "def", "class", "try"], 0, "Loops"),
  ("Which symbol starts a single-line comment?", ["//", "/*", "#", "--"], 2, "Syntax"),
  ("What is the purpose of __init__ in a class?", ["Delete an object", "Initialize an instance", "Import a module", "Handle errors"], 1, "OOP"),
  ("Which expression checks whether x is in items?", ["x has items", "x inside items", "x in items", "items contains x"], 2, "Membership"),
  ("What does a list comprehension produce?", ["A generator only", "A new list", "A tuple", "A dictionary always"], 1, "Comprehensions")
 ],
 "java": [
  ("Which keyword creates an object?", ["class", "new", "this", "void"], 1, "Objects"),
  ("Which concept allows a subclass to reuse parent behaviour?", ["Encapsulation", "Inheritance", "Compilation", "Casting"], 1, "Inheritance"),
  ("Which collection does not allow duplicate elements?", ["ArrayList", "LinkedList", "HashSet", "Vector"], 2, "Collections"),
  ("Which keyword prevents a method from being overridden?", ["static", "final", "private", "super"], 1, "Polymorphism"),
  ("What is the default value of an instance int field?", ["0", "null", "-1", "undefined"], 0, "Types"),
  ("Which block is used to handle an exception?", ["catch", "throws", "final", "assert"], 0, "Exceptions"),
  ("Which is the entry-point method signature?", ["start()", "main(String[] args)", "run()", "init()"], 1, "Execution"),
  ("What does private provide?", ["Package import", "Access restriction", "Inheritance", "Threading"], 1, "Encapsulation"),
  ("Which interface represents insertion-ordered unique elements?", ["Set", "List", "LinkedHashSet", "Queue"], 2, "Collections"),
  ("What is method overloading?", ["Same name, different parameter lists", "Same signature in child", "Hiding a field", "Changing return at runtime"], 0, "Polymorphism")
 ],
 "html": [
  ("Which element is the main page heading?", ["<head>", "<h1>", "<title>", "<header1>"], 1, "Semantic HTML"),
  ("Which attribute provides alternative text for an image?", ["src", "title", "alt", "href"], 2, "Accessibility"),
  ("Which element is used for navigation links?", ["<nav>", "<aside>", "<main>", "<figure>"], 0, "Semantic HTML"),
  ("Which attribute connects a label to an input?", ["name", "for", "action", "target"], 1, "Forms"),
  ("Where does metadata normally belong?", ["<body>", "<footer>", "<head>", "<main>"], 2, "Document structure"),
  ("Which element represents a table row?", ["<td>", "<tr>", "<th>", "<table-row>"], 1, "Tables"),
  ("Which input type is intended for email addresses?", ["text", "mail", "email", "address"], 2, "Forms"),
  ("Which element embeds an external page?", ["<embedpage>", "<iframe>", "<link>", "<object-page>"], 1, "Embedding"),
  ("What does semantic HTML improve?", ["Only font size", "Meaning and accessibility", "Image compression", "Server speed"], 1, "Accessibility"),
  ("Which attribute makes a form control mandatory?", ["validate", "required", "must", "checked"], 1, "Forms")
 ],
 "css": [
  ("Which selector targets an element with id='hero'?", [".hero", "#hero", "hero", "*hero"], 1, "Selectors"),
  ("Which property controls text colour?", ["font-style", "color", "background", "text-weight"], 1, "Typography"),
  ("In flexbox, which property aligns items on the main axis?", ["align-items", "justify-content", "flex-wrap", "order"], 1, "Flexbox"),
  ("Which unit is relative to the root font size?", ["em", "rem", "px", "vh"], 1, "Units"),
  ("Which property adds space inside an element border?", ["margin", "gap", "padding", "outline"], 2, "Box model"),
  ("Which at-rule is used for responsive breakpoints?", ["@screen", "@media", "@responsive", "@device"], 1, "Responsive design"),
  ("Which layout system is designed for two-dimensional rows and columns?", ["Float", "Grid", "Inline", "Position"], 1, "Grid"),
  ("Which value hides an element and removes its layout space?", ["visibility:hidden", "opacity:0", "display:none", "filter:none"], 2, "Display"),
  ("Which property controls stacking order?", ["z-index", "stack", "layer", "depth"], 0, "Positioning"),
  ("What does box-sizing:border-box include in the declared width?", ["Content only", "Content, padding and border", "Margin too", "Only border"], 1, "Box model")
 ]
}
GENERIC = [
 ("What is the primary purpose of {skill}?", ["To solve problems in its domain", "To replace every programming language", "To store passwords only", "To design hardware only"], 0, "Core purpose"),
 ("Which is the best first step when using {skill} on a new task?", ["Choose tools randomly", "Clarify requirements and constraints", "Skip testing", "Copy an unrelated solution"], 1, "Workflow"),
 ("How should a result produced with {skill} be checked?", ["Assume it is correct", "Validate it against requirements", "Avoid feedback", "Delete the evidence"], 1, "Validation"),
 ("When a {skill} task fails, what is the strongest approach?", ["Change everything at once", "Reproduce and isolate the issue", "Ignore the error", "Blame the platform"], 1, "Troubleshooting"),
 ("Which practice generally improves work in {skill}?", ["Document decisions and test outcomes", "Avoid naming conventions", "Never review work", "Skip security"], 0, "Best practices"),
 ("What should guide choosing a {skill} technique?", ["The task requirements", "The newest trend only", "Random preference", "File size only"], 0, "Decision making"),
 ("What is a useful way to demonstrate {skill} proficiency?", ["A verifiable practical project", "A self-declared badge", "An unrelated screenshot", "A copied claim"], 0, "Evidence"),
 ("Why is feedback important when learning {skill}?", ["It identifies gaps for improvement", "It guarantees perfection", "It replaces practice", "It removes requirements"], 0, "Learning"),
 ("Which action is safest before changing a working {skill} solution?", ["Make an untracked change", "Understand impact and keep a rollback", "Delete tests", "Disable validation"], 1, "Change management"),
 ("What indicates a robust {skill} solution?", ["Works only once", "Meets requirements and handles edge cases", "Has the most code", "Uses no documentation"], 1, "Quality")
]
THEORY = {
 "python": [
  ("Explain the difference between a list and a tuple, and give a use case for each.", ["list", "tuple", "mutable", "immutable"], ["sequence", "change", "fixed"]),
  ("Describe how you would handle an exception when reading a file.", ["try", "except", "with", "file"], ["error", "close", "finally"]),
  ("Explain how a function with parameters and a return value helps organise a program.", ["function", "parameter", "return"], ["reuse", "input", "output"])
 ],
 "java": [
  ("Explain encapsulation and how access modifiers support it.", ["encapsulation", "private", "public"], ["data", "access", "protect"]),
  ("Compare method overloading and overriding with an example.", ["overloading", "overriding"], ["parameter", "subclass", "signature"]),
  ("Describe how you would handle an exception in a file-processing task.", ["try", "catch"], ["exception", "resource", "finally"])
 ],
 "html": [
  ("Explain semantic HTML and why it matters for accessibility.", ["semantic", "html"], ["accessibility", "meaning", "screen reader"]),
  ("Describe how a form sends user input and how labels improve usability.", ["form", "input", "label"], ["submit", "for", "accessibility"]),
  ("Explain how you would structure a responsive page using semantic elements.", ["header", "main"], ["nav", "footer", "responsive"])
 ],
 "css": [
  ("Explain the CSS box model and how box-sizing changes width calculations.", ["box model", "padding", "border"], ["margin", "content", "border-box"]),
  ("Compare Flexbox and Grid and give a suitable use case for each.", ["flexbox", "grid"], ["one-dimensional", "two-dimensional", "layout"]),
  ("Describe how you would make a layout responsive for mobile screens.", ["media", "breakpoint"], ["flex", "grid", "viewport"])
 ]
}

def _db():
    from core import DB
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with _db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS skill_assessment (
          assessment_id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL,
          skill_name TEXT NOT NULL, assessment_type TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'In Progress', questions_json TEXT NOT NULL,
          answers_json TEXT NOT NULL DEFAULT '{}', started_at TEXT NOT NULL,
          deadline_at TEXT NOT NULL, submitted_at TEXT, elapsed_seconds INTEGER,
          mcq_score REAL, theory_score REAL, total_score REAL, proficiency TEXT,
          verification_status TEXT, feedback_json TEXT,
          FOREIGN KEY(student_id) REFERENCES student(student_id));
        CREATE INDEX IF NOT EXISTS idx_assessment_student_skill
          ON skill_assessment(student_id, skill_name, assessment_type);
        CREATE TABLE IF NOT EXISTS skill_learning (
          student_id INTEGER NOT NULL, skill_name TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'Not Started', completed_at TEXT,
          PRIMARY KEY(student_id, skill_name),
          FOREIGN KEY(student_id) REFERENCES student(student_id));
        """)
        # Add verification metadata without destroying legacy skill rows.
        cols = {r[1] for r in c.execute("PRAGMA table_info(student_skill)")}
        for name, typ in [("verification_status", "TEXT DEFAULT 'Legacy unverified'"),
                          ("assessment_score", "REAL"), ("proficiency_level", "TEXT")]:
            if name not in cols:
                c.execute(f"ALTER TABLE student_skill ADD COLUMN {name} {typ}")

def _sid(email):
    with _db() as c:
        row=c.execute("SELECT student_id FROM student WHERE email=?", (email.lower(),)).fetchone()
        if not row: raise ValueError("Student session is invalid. Please log in again.")
        return row[0]

POST_LEARNING_BANK = {
 "python": [
  ("What is printed by: values = [2, 4, 6]; print([x//2 for x in values])?", ["[1, 2, 3]", "[2, 4, 6]", "[1.0, 2.0, 3.0]", "An error"], 0, "Comprehensions"),
  ("Which statement safely opens a text file and closes it after the block?", ["open with a manual close only", "with open(...) as file", "read_text without a path", "try without a file handle"], 1, "File handling"),
  ("What does dict.get('missing', 0) return when the key is absent?", ["KeyError", "None always", "0", "An empty dictionary"], 2, "Dictionaries"),
  ("Which approach avoids changing a list while iterating over that same list?", ["Iterate over a copy or build a new list", "Remove every item in the loop", "Change the list index randomly", "Use a global variable"], 0, "List processing"),
  ("What does a Python decorator commonly do?", ["Deletes a function", "Wraps or modifies callable behaviour", "Converts a list to a tuple", "Starts a database"], 1, "Functions"),
  ("Which expression checks whether a dictionary contains a key?", ["value in dictionary.values()", "key in dictionary", "dictionary.has(key)", "dictionary == key"], 1, "Dictionaries"),
  ("What is the purpose of a virtual environment?", ["To isolate project dependencies", "To speed up the CPU", "To replace Python syntax", "To host a website"], 0, "Environment"),
  ("Which exception is raised when converting 'abc' with int('abc')?", ["TypeError", "IndexError", "ValueError", "NameError"], 2, "Exceptions"),
  ("What does enumerate(items) provide in a loop?", ["Only the last item", "Index and item pairs", "Sorted values", "A dictionary copy"], 1, "Iteration"),
  ("Which structure is best for repeated key-based lookup?", ["Tuple", "Dictionary", "String", "Range"], 1, "Data structures")
 ],
 "java": [
  ("Which collection maintains insertion order and permits duplicates?", ["HashSet", "ArrayList", "TreeSet", "Map"], 1, "Collections"),
  ("What happens when a subclass overrides an instance method?", ["Subclass implementation is selected at runtime", "Both methods are deleted", "The parent class cannot compile", "The method becomes static"], 0, "Polymorphism"),
  ("Which keyword refers to the current object?", ["super", "this", "new", "extends"], 1, "Objects"),
  ("Which block is typically used for cleanup whether an exception occurs or not?", ["catch", "throws", "finally", "assert"], 2, "Exceptions"),
  ("What does a Java interface primarily define?", ["A contract of methods and constants", "A database table", "A package manager", "A constructor body"], 0, "Interfaces"),
  ("Which access level allows access only within the declaring class?", ["public", "protected", "private", "default"], 2, "Encapsulation"),
  ("What is the result of 7 / 2 when both operands are int?", ["3", "3.5", "4", "Compilation error"], 0, "Types"),
  ("Which collection is designed for key-value pairs?", ["ArrayList", "HashMap", "HashSet", "LinkedList"], 1, "Collections"),
  ("What does the static keyword indicate for a method?", ["It belongs to the class rather than an instance", "It can never be called", "It must return a String", "It is automatically private"], 0, "Class members"),
  ("Why use generics such as List<String>?", ["To enforce compile-time type safety", "To make all values numeric", "To remove objects from memory", "To avoid importing classes"], 0, "Generics")
 ],
 "html": [
  ("Which attribute associates a form control with a form by its id?", ["form", "for", "action", "method"], 0, "Forms"),
  ("Which element groups a caption with a figure?", ["<summary>", "<figcaption>", "<caption>", "<legend>"], 1, "Semantic HTML"),
  ("Which attribute opens a link in a new browsing context?", ["target", "rel", "src", "download"], 0, "Links"),
  ("Which element is used to provide multiple source files for media?", ["<track>", "<source>", "<media>", "<option>"], 1, "Media"),
  ("What does the required attribute do on a supported form field?", ["Makes it read-only", "Requires a value before submission", "Hides the field", "Encrypts the value"], 1, "Forms"),
  ("Which element represents the main content unique to a document?", ["<main>", "<aside>", "<footer>", "<head>"], 0, "Document structure"),
  ("Which attribute gives an input an accessible programmatic name when a visible label is not used?", ["aria-label", "placeholder only", "autofocus", "autocomplete"], 0, "Accessibility"),
  ("Which element is appropriate for a self-contained composition such as a blog post?", ["<article>", "<span>", "<b>", "<br>"], 0, "Semantic HTML"),
  ("What does the defer attribute do for a classic external script?", ["Runs it after document parsing", "Runs it before HTML parsing", "Blocks the browser forever", "Turns it into CSS"], 0, "Script loading"),
  ("Which attribute specifies where a form submits its data?", ["action", "alt", "scope", "colspan"], 0, "Forms")
 ],
 "css": [
  ("Which selector has the highest specificity among these?", ["div", ".card", "#main", "*"], 2, "Specificity"),
  ("Which property controls the space between grid tracks?", ["gap", "padding", "outline", "overflow"], 0, "Grid"),
  ("What does position: sticky generally do?", ["Keeps an element in normal flow until a scroll threshold", "Removes it from the document", "Always fixes it to the viewport", "Makes it invisible"], 0, "Positioning"),
  ("Which unit is relative to the viewport width?", ["vw", "rem", "em", "pt"], 0, "Units"),
  ("Which pseudo-class selects an element when the pointer is over it?", [":focus", ":active", ":hover", ":visited"], 2, "Pseudo-classes"),
  ("Which property controls whether content is clipped or scrollable?", ["overflow", "display", "float", "font-weight"], 0, "Overflow"),
  ("What does flex-shrink control?", ["How flex items shrink when space is insufficient", "The order of items", "The main axis direction", "Text line height"], 0, "Flexbox"),
  ("Which rule defines named animation keyframes?", ["@media", "@font-face", "@keyframes", "@supports"], 2, "Animation"),
  ("Which property sets the minimum width of an element?", ["min-width", "max-width", "width-limit", "flex-basis"], 0, "Sizing"),
  ("What does object-fit: cover do to replaced content?", ["Fills the box while preserving aspect ratio and cropping if needed", "Stretches without preserving ratio", "Removes the image", "Repeats the image"], 0, "Images")
 ]
}

POST_LEARNING_THEORY = {
 "python": [
  ("Write a short example of filtering a list with a condition and explain the result.", ["filter", "list", "condition"], ["comprehension", "true", "result"]),
  ("Explain why a context manager is useful when working with files.", ["with", "file"], ["close", "resource", "exception"]),
  ("Describe how you would validate input and handle an invalid numeric value.", ["valueerror", "try", "input"], ["validation", "except", "message"])
 ],
 "java": [
  ("Explain how an interface can help two classes follow the same contract.", ["interface", "method"], ["implement", "contract", "class"]),
  ("Describe the difference between an ArrayList and a HashSet for storing values.", ["arraylist", "hashset"], ["duplicate", "order", "unique"]),
  ("Explain how you would handle an invalid number entered by a user.", ["exception", "try", "catch"], ["input", "number", "message"])
 ],
 "html": [
  ("Describe how you would make a form usable with a keyboard and assistive technology.", ["label", "input"], ["keyboard", "accessible", "focus"]),
  ("Explain when you would use main, article and section in a page.", ["main", "article", "section"], ["content", "independent", "group"]),
  ("Describe two ways to improve loading behaviour for page resources.", ["defer", "image"], ["lazy", "script", "loading"])
 ],
 "css": [
  ("Explain how CSS specificity decides which competing declaration wins.", ["specificity", "selector"], ["id", "class", "order"]),
  ("Describe a responsive layout using Grid or Flexbox and a breakpoint.", ["grid", "flexbox"], ["media", "breakpoint", "layout"]),
  ("Explain how overflow and min-width can affect a narrow mobile layout.", ["overflow", "min-width"], ["scroll", "content", "container"])
 ]
}

def questions_for(skill, post_learning=False):
    key=skill.lower()
    if post_learning and key in POST_LEARNING_BANK:
        mcq=POST_LEARNING_BANK[key]
        theory=POST_LEARNING_THEORY[key]
        return {"mcq":[{"q":q,"options":o,"correct":a,"topic":t} for q,o,a,t in mcq],
                "theory":[{"q":q,"must":m,"bonus":b} for q,m,b in theory]}
    if key in BANK: mcq=BANK[key]
    elif "javascript" in key or key=="js": mcq=[
      ("Which keyword declares a block-scoped variable?", ["var", "let", "define", "dim"], 1, "Variables"),
      ("Which operator checks strict equality?", ["==", "=", "===", "!="], 2, "Equality"),
      ("Which method selects an element by CSS selector?", ["getElement", "querySelector", "selectNode", "find"], 1, "DOM"),
      ("What does JSON.parse do?", ["Converts JSON text to a value", "Creates JSON text", "Fetches a URL", "Compiles JS"], 0, "JSON"),
      ("Which array method creates a new transformed array?", ["push", "map", "pop", "sort"], 1, "Arrays"),
      ("Which construct handles rejected promises?", ["catch", "switch", "case", "finally only"], 0, "Async"),
      ("What does === compare?", ["Values after coercion", "Value and type", "Only references", "Only strings"], 1, "Types"),
      ("Which keyword defines a class?", ["object", "class", "struct", "prototype"], 1, "OOP"),
      ("What does addEventListener register?", ["A callback for an event", "A CSS class", "A route", "A module"], 0, "Events"),
      ("Which syntax creates an arrow function?", ["->", "=>", "::", "**"], 1, "Functions")]
    else:
      mcq=[(q.format(skill=skill),o,a,t) for q,o,a,t in GENERIC]
    theory=THEORY.get(key, [
      (f"Explain the core concepts and typical workflow involved in {skill}.", [skill.lower(), "concept"], ["workflow", "example"]),
      (f"Describe a practical problem you could solve using {skill}, including your approach.", [skill.lower(), "problem"], ["approach", "steps", "result"]),
      (f"What common errors or limitations should a practitioner consider when using {skill}?", [skill.lower(), "error"], ["test", "limit", "validation"])
    ])
    return {"mcq":[{"q":q,"options":o,"correct":a,"topic":t} for q,o,a,t in mcq],
            "theory":[{"q":q,"must":m,"bonus":b} for q,m,b in theory]}

def _level_questions(skill, level, attempt_no):
    """Generate a distinct contextualised question set per skill level and attempt."""
    base = questions_for(skill)
    level = level if level in ("Beginner", "Basic", "Intermediate", "Advanced") else "Beginner"
    contexts = {
    "Beginner": [
        "You are learning {skill}. ",
        "In a first-week {skill} exercise, ",
        "While practising {skill} fundamentals, ",
        "A beginner is trying {skill}. ",
        "For a simple {skill} task, ",
        "During an introductory {skill} lesson, ",
        "A learner is reviewing {skill} basics. ",
        "In a guided {skill} example, ",
        "For a starter {skill} assignment, ",
        "While exploring basic {skill} features, ",
        "A student begins a {skill} exercise. ",
        "In a simple classroom {skill} task, ",
        "While learning the vocabulary of {skill}, ",
        "For an entry-level {skill} question, ",
        "During basic {skill} practice, ",
        "A new learner works with {skill}. ",
        "In an introductory {skill} project, ",
        "While revising the basics of {skill}, ",
        "For a beginner-friendly {skill} example, ",
        "At the start of learning {skill}, "
    ],
    "Basic": [
        "While completing a basic {skill} task, ",
        "For a routine {skill} workflow, ",
        "In a foundational {skill} exercise, ",
        "When applying a core {skill} feature, ",
        "For a standard {skill} assignment, ",
        "During regular {skill} practice, ",
        "In a simple real-world {skill} task, ",
        "When using a common {skill} technique, ",
        "For a typical {skill} requirement, ",
        "While implementing a basic {skill} solution, ",
        "In a day-to-day {skill} workflow, ",
        "When checking a core {skill} concept, ",
        "For a small {skill} project, ",
        "While working through a standard {skill} example, ",
        "In a basic troubleshooting task for {skill}, ",
        "When selecting a familiar {skill} feature, ",
        "For an ordinary {skill} use case, ",
        "While reviewing common {skill} practices, ",
        "In a routine {skill} implementation, ",
        "When completing a foundational {skill} task, "
    ],
    "Intermediate": [
        "In a practical {skill} project, ",
        "When debugging a {skill} implementation, ",
        "For an applied {skill} scenario, ",
        "While integrating {skill} into a system, ",
        "When comparing approaches in {skill}, ",
        "For a multi-step {skill} requirement, ",
        "While testing a {skill} component, ",
        "In a moderately complex {skill} workflow, ",
        "When improving a {skill} solution, ",
        "For a team-based {skill} task, ",
        "While analysing a {skill} use case, ",
        "When handling an edge case in {skill}, ",
        "In a project that depends on {skill}, ",
        "While reviewing a {skill} design decision, ",
        "For an application-level {skill} challenge, ",
        "When diagnosing a defect involving {skill}, ",
        "In a performance-aware {skill} task, ",
        "While refactoring a {skill} implementation, ",
        "When validating a {skill} feature, ",
        "For a practical intermediate {skill} challenge, "
    ],
    "Advanced": [
        "While designing a production-grade {skill} solution, ",
        "For a complex {skill} engineering task, ",
        "When optimising an advanced {skill} system, ",
        "While evaluating architectural trade-offs in {skill}, ",
        "For a high-scale {skill} deployment, ",
        "When analysing failure modes in {skill}, ",
        "While securing a production {skill} workflow, ",
        "In a performance-critical {skill} system, ",
        "When designing resilient {skill} components, ",
        "For an advanced {skill} integration challenge, ",
        "While reviewing scalability constraints in {skill}, ",
        "When choosing between competing {skill} architectures, ",
        "For a complex debugging case involving {skill}, ",
        "While planning a maintainable {skill} platform, ",
        "In a production incident involving {skill}, ",
        "When assessing reliability in a {skill} system, ",
        "For an expert-level {skill} design review, ",
        "While tuning a demanding {skill} workload, ",
        "When managing complex dependencies in {skill}, ",
        "In an advanced {skill} engineering scenario, "
    ]
}
    frames = contexts[level]
    mcq = []
    for i, original in enumerate(base["mcq"]):
        q = dict(original)
        q["q"] = frames[(attempt_no + i * 3) % len(frames)].format(skill=skill) + q["q"]
        # Rotate choices deterministically so the correct option is recalculated correctly.
        shift = (attempt_no + i) % len(q["options"])
        q["options"] = q["options"][shift:] + q["options"][:shift]
        q["correct"] = (q["correct"] - shift) % len(q["options"])
        mcq.append(q)
    # Rotate the question order independently of the wording.
    offset = (attempt_no * 3) % max(1, len(mcq))
    mcq = mcq[offset:] + mcq[:offset]
    theory = []
    for i, original in enumerate(base["theory"]):
        q = dict(original)
        q["q"] = frames[(attempt_no + i * 5) % len(frames)].format(skill=skill) + q["q"]
        theory.append(q)
    return {"mcq": mcq, "theory": theory}


def start(email, skill, kind="Initial Verification", level="Beginner", force=False):
    sid=_sid(email); now=datetime.now(timezone.utc)
    with _db() as c:
        if not force:
            row=c.execute("""SELECT assessment_id FROM skill_assessment
                WHERE student_id=? AND skill_name=? AND assessment_type=?
                AND status IN ('In Progress','Submitted') ORDER BY assessment_id DESC LIMIT 1""",
                (sid,skill,kind)).fetchone()
            if row and c.execute("SELECT status FROM skill_assessment WHERE assessment_id=?",(row[0],)).fetchone()[0]=="In Progress":
                return row[0]
        attempt_no = c.execute("SELECT COUNT(*) FROM skill_assessment WHERE student_id=? AND skill_name=?", (sid, skill)).fetchone()[0]
        if kind == "Post-Learning Assessment 2":
            qs = questions_for(skill, post_learning=True)
            # Keep the post-learning bank distinct from the initial verification bank.
            if skill.lower() not in POST_LEARNING_BANK:
                qs = _level_questions(skill, level, attempt_no + 7)
        else:
            qs = _level_questions(skill, level, attempt_no)
        cur=c.execute("""INSERT INTO skill_assessment
          (student_id,skill_name,assessment_type,questions_json,started_at,deadline_at,proficiency)
          VALUES(?,?,?,?,?,?,?)""",(sid,skill,kind,json.dumps(qs),now.isoformat(),(now+timedelta(seconds=LIMIT_SECONDS)).isoformat(),level))
        return cur.lastrowid

def get(assessment_id, email):
    sid=_sid(email)
    with _db() as c:
        row=c.execute("SELECT * FROM skill_assessment WHERE assessment_id=? AND student_id=?",(assessment_id,sid)).fetchone()
        if not row: return None
        d=dict(row); d["level"] = d.get("proficiency"); d["questions"]=json.loads(d.pop("questions_json")); d["answers"]=json.loads(d.pop("answers_json"))
        d["feedback"]=json.loads(d["feedback_json"]) if d.get("feedback_json") else {}
        return d

def save_answer(assessment_id,email,key,value):
    sid=_sid(email)
    with _db() as c:
        row=c.execute("SELECT answers_json,status,deadline_at FROM skill_assessment WHERE assessment_id=? AND student_id=?",(assessment_id,sid)).fetchone()
        if not row or row["status"]!="In Progress": return False
        if datetime.now(timezone.utc)>=datetime.fromisoformat(row["deadline_at"]): return False
        answers=json.loads(row["answers_json"]); answers[str(key)]=value
        c.execute("UPDATE skill_assessment SET answers_json=? WHERE assessment_id=? AND student_id=?",(json.dumps(answers),assessment_id,sid))
        return True

def _score_theory(questions, answers):
    results=[]; total=0
    for i,q in enumerate(questions):
        answer=str(answers.get(f"t{i}","")).strip().lower()
        words=set(re.findall(r"[a-z0-9+#-]+",answer))
        must=set(q["must"]); bonus=set(q["bonus"])
        required=sum(1 for x in must if x in answer)
        extra=sum(1 for x in bonus if x in answer)
        length=min(1.0,len(words)/45)
        score=round(100*(.65*required/max(1,len(must))+.2*extra/max(1,len(bonus))+.15*length))
        if len(words)<8: score=min(score,20)
        total+=score
        results.append({"question":q["q"],"answer":answer,"score":score,
                        "feedback":"Add more relevant concepts and a concrete example." if score<60 else "Good coverage; strengthen with a practical example." if score<85 else "Strong coverage of the expected concepts."})
    return round(total/max(1,len(questions)),1),results

def submit(assessment_id,email,auto=False):
    sid=_sid(email); now=datetime.now(timezone.utc)
    with _db() as c:
        row=c.execute("SELECT * FROM skill_assessment WHERE assessment_id=? AND student_id=?",(assessment_id,sid)).fetchone()
        if not row: raise ValueError("Assessment not found.")
        if row["status"]=="Submitted": return dict(row)
        expired = now >= datetime.fromisoformat(row["deadline_at"])
        auto = bool(auto or expired)
        questions=json.loads(row["questions_json"]); answers=json.loads(row["answers_json"])
        mcq=questions["mcq"]; theory=questions["theory"]
        right=sum(1 for i,q in enumerate(mcq) if answers.get(f"m{i}")==q["correct"])
        mcq_score=right*10.0
        theory_score,theory_feedback=_score_theory(theory,answers)
        total=round(mcq_score*.7+theory_score*.3,1)
        proficiency="Beginner" if total<40 else "Basic" if total<60 else "Intermediate" if total<80 else "Advanced"
        verification="Not Verified" if total<40 else "Basic Knowledge" if total<60 else "Verified" if total<80 else "Highly Proficient"
        elapsed=max(0,min(LIMIT_SECONDS,int((now-datetime.fromisoformat(row["started_at"])).total_seconds())))
        feedback={"mcq_correct":right,"mcq_total":len(mcq),"theory":theory_feedback,
                  "strengths":[x["topic"] for i,x in enumerate(mcq) if answers.get(f"m{i}")==x["correct"]],
                  "weaknesses":[x["topic"] for i,x in enumerate(mcq) if answers.get(f"m{i}")!=x["correct"]],
                  "note":"Theory scoring uses a transparent keyword/completeness rubric; it is not a substitute for expert review.",
                  "auto_submitted":bool(auto)}
        c.execute("""UPDATE skill_assessment SET status='Submitted',submitted_at=?,elapsed_seconds=?,
          mcq_score=?,theory_score=?,total_score=?,proficiency=?,verification_status=?,feedback_json=?
          WHERE assessment_id=? AND student_id=?""",(now.isoformat(),elapsed,mcq_score,theory_score,total,proficiency,verification,json.dumps(feedback),assessment_id,sid))
        if row["assessment_type"] in ("Initial Verification", "Reassessment", "Post-Learning Assessment 2"):
            skill_level = "Known" if total >= 80 else "Partial"
            if verification == "Not Verified":
                c.execute("DELETE FROM student_skill WHERE student_id=? AND skill_id=(SELECT skill_id FROM skill WHERE standard_name=?)",
                          (sid, row["skill_name"]))
            else:
                c.execute("""INSERT INTO student_skill(student_id,skill_id,proficiency,verification_status,assessment_score,proficiency_level)
                  SELECT ?,skill_id,?,?,?,? FROM skill WHERE standard_name=?
                  ON CONFLICT(student_id,skill_id) DO UPDATE SET proficiency=excluded.proficiency,
                  verification_status=excluded.verification_status,assessment_score=excluded.assessment_score,
                  proficiency_level=excluded.proficiency_level""",
                  (sid,skill_level,verification,total,proficiency,row["skill_name"]))
        return {"assessment_id":assessment_id,"total_score":total,"verification_status":verification,
                "proficiency":proficiency,"mcq_score":mcq_score,"theory_score":theory_score,"feedback":feedback}

def mark_learning_complete(email,skill):
    sid=_sid(email)
    with _db() as c:
        c.execute("""INSERT INTO skill_learning(student_id,skill_name,status,completed_at)
          VALUES(?,?,'Completed',?) ON CONFLICT(student_id,skill_name)
          DO UPDATE SET status='Completed',completed_at=excluded.completed_at""",(sid,skill,datetime.now(timezone.utc).isoformat()))

def learning_status(email,skill):
    sid=_sid(email)
    with _db() as c:
        r=c.execute("SELECT status,completed_at FROM skill_learning WHERE student_id=? AND skill_name=?",(sid,skill)).fetchone()
        return dict(r) if r else {"status":"Not Started","completed_at":None}

def history(email,skill=None):
    sid=_sid(email)
    with _db() as c:
        if skill:
            rows=c.execute("SELECT assessment_id,assessment_type,status,started_at,submitted_at,total_score,proficiency,verification_status FROM skill_assessment WHERE student_id=? AND skill_name=? ORDER BY assessment_id DESC",(sid,skill)).fetchall()
        else:
            rows=c.execute("SELECT assessment_id,skill_name,assessment_type,status,started_at,submitted_at,total_score,proficiency,verification_status FROM skill_assessment WHERE student_id=? ORDER BY assessment_id DESC",(sid,)).fetchall()
        return [dict(r) for r in rows]

def verified_skills(email):
    sid=_sid(email)
    with _db() as c:
        rows=c.execute("""SELECT s.standard_name,ss.proficiency_level,ss.assessment_score
          FROM student_skill ss JOIN skill s USING(skill_id)
          WHERE ss.student_id=? AND ss.verification_status IN ('Verified','Highly Proficient')""",(sid,)).fetchall()
        return {r["standard_name"]:("Known" if r["proficiency_level"] in ("Advanced","Intermediate") else "Partial") for r in rows}

def skill_status(email,skill):
    sid=_sid(email)
    with _db() as c:
        r=c.execute("""SELECT verification_status,assessment_score,proficiency_level FROM student_skill
          JOIN skill USING(skill_id) WHERE student_id=? AND standard_name=?""",(sid,skill)).fetchone()
        return dict(r) if r else {"verification_status":"Assessment Pending","assessment_score":None,"proficiency_level":"Pending"}
