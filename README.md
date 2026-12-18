# CareerGuide: AI-Based Personalized Career Recommendation and Dynamic Skill Gap Analysis System

Minor project (RGPV, B.Tech CSE). Career recommendation, NLP skill extraction, skill gap analysis, prerequisite
graph, dynamic learning roadmap, progress tracking and career comparison. This version adds a pretrained
sentence-embedding model (MiniLM), a hybrid explainable recommender and a four-way gap analysis.

## Run (Python 3.10+)
    pip install -r requirements.txt
    python download_model.py        # once, needs internet (~90 MB). Optional: see "Offline use"
    streamlit run app.py
The SQLite database (`career_v2.db`) is created next to `app.py` on first run. Existing databases are kept and
migrated; the upgrade adds **no** tables or columns.
Tests: `python -m unittest -v`   Metrics: `python evaluate.py`   Threshold tuning: `python calibrate.py`

If `sentence-transformers` or the model is missing, the app still works: semantic features switch off, the
sidebar/messages say so, and the hybrid score re-weights the remaining components.

## 1. AI/ML architecture

    app.py / ui.py  (Streamlit only, no algorithms)
          |
        core.py     database + stable facade (core.recommend, core.gap, ...)
          |
    +-----+-------------------------------------------------------------+
    | skill_matcher.py   alias -> fuzzy -> semantic skill extraction     |
    | recommender.py     hybrid score, explanations, career comparison   |
    | analysis.py        gap classification, NetworkX roadmap, progress  |
    | embeddings.py      MiniLM loading, embedding cache, fallback       |
    | kb.py / config.py  prerequisite graph, aliases / all weights+thresholds |
    +--------------------------------------------------------------------+
          data.py       careers, skills, aliases, prerequisites, skill descriptions

### Which technique is where

| Kind | Technique | Where |
|---|---|---|
| **Pretrained model** | `sentence-transformers/all-MiniLM-L6-v2` (384-d sentence embeddings) | `embeddings.py`; used by `skill_matcher.py`, `recommender.py`, `analysis.py` |
| **Traditional ML / NLP** | TF-IDF + cosine similarity (scikit-learn) | `recommender._tfidf` (kept from the original engine) |
| **Traditional ML / NLP** | spaCy `PhraseMatcher` alias matching (regex fallback if spaCy is absent) | `skill_matcher._alias_hits` |
| **String similarity** | difflib fuzzy matching for typos | `skill_matcher.analyze_skills` |
| **Rule based** | interest keyword overlap, weighted skill coverage, time/beginner adjustments | `recommender.recommend_detailed` |
| **Graph algorithm** | NetworkX DiGraph of prerequisites: ancestors/descendants, topological sort | `kb.py`, `analysis.py` |

Nothing is trained in this project: MiniLM is used as-is (inference only), TF-IDF is fitted on the 21 career
documents at request time, and everything else is deterministic. There are no random scores.

### MiniLM in one paragraph
MiniLM (all-MiniLM-L6-v2) is a small transformer (6 layers, 22M parameters) fine-tuned so that sentences with
similar meaning get nearby 384-dimensional vectors. We L2-normalise each vector, so cosine similarity is a dot
product between -1 and 1. "Building websites" and "frontend development" land close together even though they
share no words, which TF-IDF cannot do. It runs on CPU, locally, after the first download.

## 2. Semantic skill matching (`skill_matcher.py`)
Input text is split on commas, `;`, new lines and "and". Each phrase goes through, in order:
1. **Alias match** (spaCy PhraseMatcher): "ReactJS", "k8s", "mysql".
2. **Fuzzy match** (difflib, ratio >= 0.82, at least 4 characters): "pyhton" -> Python.
3. **Semantic match** (MiniLM): only for phrases of <= 4 words, only if the best skill scores >= `semantic_direct`
   (0.70) **and** beats the runner-up by >= `semantic_margin` (0.06). Ambiguous phrases are never auto-matched.

The result has two separate lists:
- **direct**: skills the text names. These are saved when the student presses "Add skills".
- **suggested**: other skills with similarity >= `semantic_suggest` (0.40) plus prerequisites of the named skills
  from the graph. They are **not saved**. The student must tick the ones they really have.

Example: "Building websites using React" -> direct `React`; suggested `JavaScript`, `CSS`, `HTML`, ...
Skill text for the embeddings is "name. one-line description. Also known as: aliases" (`SKILL_DESCRIPTIONS` in `data.py`).
Embeddings of all skills and careers are cached in memory and in `.cache/*.npy`; the cache key hashes the texts and
the model name, so editing `data.py` or changing the model recomputes automatically.

## 3. Hybrid recommendation (`recommender.py`)

    match score = 100 x  SUM( w_k x c_k )  x  adjustments          (weights re-normalised over available components)

| Component | Default weight | Definition (all values 0..1) |
|---|---|---|
| `tfidf` | 0.20 | TF-IDF cosine similarity of (interests + preference + branch + skills) to the career document, divided by the best career's value |
| `semantic` | 0.25 | MiniLM cosine similarity of the profile text ("Interested in ...; Skills: ...") to the career text, divided by the best career's value. Dropped if MiniLM is unavailable |
| `student_skills` | 0.10 | relevant skill credit / (total skill credit + 2). How useful the skills you hold are for this career (credit: Known 1, Partial 0.5) |
| `interests` | 0.20 | share of the career's interest keywords found in your interests (floor 0.8 if you named the role as a preference) |
| `required_skills` | 0.25 | importance-weighted share of the career's required skills you have (Known 1, Partial 0.5) |

Adjustments (kept from the original engine): x(1 - missing hours/3000, at most -20%) when you study < 8 h/week;
x(1 - total hours/4000, at most -15%) for a complete beginner. Weights, thresholds and these constants are in
`config.py`, or override them in `ai_config.json`, for example `{"weights": {"semantic": 0.35, "tfidf": 0.10}}`.
The score is a **relative ranking score, not a probability**: TF-IDF and semantic values are divided by the best career's value.

## 4. Explainable AI
`recommend_detailed()` returns, for each career, the component values, weights and points, the matched and missing
skills, matched interests, adjustments and plain-language bullets. Each bullet is generated from those numbers, e.g.
"SQL: you are proficient and Data Analyst requires it (importance 4 of 4)", "You cover 70% of the importance-weighted
required skills", "Missing required skills: Data Visualization, Statistics". The points always add up to the score
(`test_score_is_exactly_the_documented_formula`). In the app: Career Recommendations -> "Why ...?".

## 5. Skill gap analysis (`analysis.classify_gap`)
- **Acquired / Partially acquired / Missing**: strictly from the student's own proficiency levels, applied to the
  career's core skills plus the prerequisites they need. Similarity never promotes a skill.
- Missing skills list **related skills you hold** (graph neighbours or MiniLM >= 0.45) as context only.
- **Recommended additional**: skills the career does not require that are semantically close to it (>= 0.45) or required
  by other roles in the same domain; each shows its evidence.

## 6. Roadmap generation (`analysis.roadmap`)
1. Missing skills = required skills not Known, plus the prerequisites of anything not Known (Known skills drop out).
2. Take the induced subgraph of the prerequisite DiGraph and run a **lexicographical topological sort**, so a prerequisite
   always precedes what needs it.
3. Tie-break among skills that are ready together: higher importance (a prerequisite inherits the importance of the skills it
   unlocks, so foundations rise), then the skill that unlocks more missing skills, then name.
4. Hours: full for missing, half for Partial; weeks = cumulative hours / weekly hours. Changing the career or hours recalculates;
   a new roadmap version is stored when the career or skill order changes. `roadmap_progress` gives completed / in progress / pending and hours.

## 7. Career comparison
Career Comparison page: choose 2 to 4 careers. For each it shows match %, skill compatibility %, acquired / partial / missing
skills, learning hours and weeks, the learning sequence and the career's requirements, plus what is shared or unique. All values
come from the recommender, gap analysis and roadmap above.

## Offline use
1. Once, with internet: `python download_model.py` (saves to `models/all-MiniLM-L6-v2`). Or run the app once online; Hugging Face caches it.
2. Afterwards set `CAREERGUIDE_OFFLINE=1` to forbid any network access. The local folder is used first.
3. Move the project folder (including `models/`) to any machine with the same `pip install`; no internet is needed.
If the model cannot be loaded, the reason is shown in the app and by `core.semantic_status()`.

## Files
- `app.py`, `ui.py`: Streamlit interface (9 pages unchanged in layout; "What-If Simulator" became "Career Comparison")
- `core.py`: database and facade; `skill_matcher.py`, `recommender.py`, `analysis.py`, `embeddings.py`, `kb.py`, `config.py`: AI engine
- `data.py`: careers, skills, aliases, prerequisites, projects and skill descriptions
- `test_app.py` (original tests), `test_ml.py` (new tests for the upgrade; 3 of them need the real MiniLM model and skip themselves without it), `evaluate.py`, `calibrate.py`, `download_model.py`

## Limitations (say these in the viva)
- Thresholds (0.70 / 0.06 / 0.40 / 0.45) are starting values. Run `python calibrate.py` and tune them on real MiniLM scores.
- "Frontend Development" or "Component-Based Development" are not skill nodes in `data.py`; the app relates such phrases to the existing skills.
- Skill hours, role requirements and resource links are estimates and mostly search links. Curate them.
- Precision@k, F1 and SUS need your own annotated samples and users; the samples in `evaluate.py` are placeholders.
- Interests are matched by keywords, not by meaning (meaning is covered by the semantic component).
