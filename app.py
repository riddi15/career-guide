import altair as alt
import pandas as pd
import streamlit as st
import core
import assessment
import ui
import learning
from data import CAREERS, SKILLS

SYSTEM_NAME = "AI-Based Personalized Career Recommendation and Dynamic Skill Gap Analysis System"
st.set_page_config(page_title="CareerGuide", layout="wide")
core.init_db()
assessment.init_db()
ui.inject()
if not core.semantic_status()["attempted"]:  # load MiniLM once per server process; the app works without it
    with st.spinner("Loading the MiniLM language model (first start only)..."):
        core.warmup()
ss = st.session_state
OPTS = ["Not Started", "In Progress", "Completed"]
GREEN, AMBER, RED, SLATE = "#9CC4B2", "#C98CA7", "#E76D83", "#D5BBB1"
PAGES = {
    "Dashboard": "Your career overview: target, progress and what to do next.",
    "My Profile": "Personal and academic details that shape your recommendations and study plan.",
    "My Skills": "Add skills and verify your knowledge through an assessment.",
    "Career Recommendations": "Careers ranked by how well they fit your interests, skills and background.",
    "Skill Gap Analysis": "Skills your target career requires compared with the skills you have.",
    "Learning Roadmap": "A personalised, ordered study plan with resources and practice projects.",
    "Progress Tracker": "Completed and pending skills for your target career.",
    "Career Comparison": "Compare careers side by side using your real skills, interests and study time.",
}


def go_to(page):
    ss.nav = page


def cta(label, page, primary=True):
    st.button(label, on_click=go_to, args=(page,), key=f"cta_{page}_{label}", type="primary" if primary else "secondary")

def begin_assessment(skill, level, kind):
    aid = assessment.start(email, skill, kind, level=level, force=True)
    ss.active_assessment_id = aid

def begin_post_learning_assessment(skill, level):
    begin_assessment(skill, level, "Post-Learning Assessment 2")
    # This callback runs before widgets are instantiated on the next rerun.
    ss.nav = "My Skills"

def submit_active_assessment(aid, attempt):
    for i in range(len(attempt["questions"]["mcq"])):
        value = ss.get(f"ass_{aid}_m{i}")
        if value is not None:
            assessment.save_answer(aid, email, f"m{i}", value)
    for i in range(len(attempt["questions"]["theory"])):
        assessment.save_answer(aid, email, f"t{i}", ss.get(f"ass_{aid}_t{i}", ""))
    assessment.submit(aid, email)

# ---------------------------------------------------------------- sign in
if "email" not in ss:
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        ui.auth_header("Welcome to CareerGuide", "Plan your engineering career with personalised recommendations and a learning roadmap.")
        with st.container(border=True):
            mode = st.radio("Account", ["Log in", "Register"], horizontal=True)
            name = st.text_input("Name") if mode == "Register" else ""
            email = st.text_input("Email").strip().lower()
            pw = st.text_input("Password (at least 8 characters)", type="password")
            if st.button(mode, type="primary"):
                if mode == "Log in" and not core.run("SELECT 1 FROM student WHERE email=?", (email,)):
                    st.warning("No account exists for this email. Select Register to create one.")
                elif mode == "Register" and not core.register(name, email, pw):
                    st.error("Enter a name, a valid unused email and a password of 8+ characters.")
                elif core.login(email, pw):
                    ss.email = email
                    st.rerun()
                else:
                    st.error("Email or password is incorrect.")
    st.stop()

# ---------------------------------------------------------------- shared state
email = ss.email
p = core.get_profile(email)
branch, year, interests, wish, hours, learn = (p[f] for f in core.FIELDS)
career = core.get_target(email)
levels = core.get_skills(email)
who = core.run("SELECT name FROM student WHERE email=?", (email,))
uname = who[0][0] if who else email

need_all, missing_all = core.gap(career, levels) if career else ([], [])
states = {s: "Completed" if levels.get(s) == "Known" else "In Progress" if levels.get(s) == "Partial" else "Not Started"
          for s in need_all}
counts = {k: sum(v == k for v in states.values()) for k in ("Completed", "In Progress", "Not Started")}
done_n = counts["Completed"]
pct = round(100 * done_n / len(need_all)) if need_all else 0
plan = core.roadmap(career, levels, hours) if career else []
# A failed self-declared skill becomes a learning gate: show only that skill until it is reassessed successfully.
recent_assessments = assessment.history(email)
latest_by_skill = {}
for item in recent_assessments:
    if item["status"] == "Submitted" and item.get("total_score") is not None and item["skill_name"] not in latest_by_skill:
        latest_by_skill[item["skill_name"]] = item
learning_gate = next((item for item in recent_assessments
                      if item["status"] == "Submitted" and item.get("total_score") is not None
                      and item["skill_name"] in (need_all if career else [])
                      and item["total_score"] < 60
                      and latest_by_skill.get(item["skill_name"], {}).get("assessment_id") == item["assessment_id"]), None)
if learning_gate:
    focus_skill = learning_gate["skill_name"]
    focus_hours = SKILLS.get(focus_skill, {}).get("hours", 12)
    plan = [{"skill": focus_skill, "hours": focus_hours, "start": 1,
             "end": max(1, int(-(-focus_hours // max(1, hours)))),
             "why": f"Your latest assessment score was {learning_gate['total_score']}%. Strengthen {focus_skill} before moving to dependent or advanced skills.",
             "unlocks": [], "foundational": not SKILLS.get(focus_skill, {}).get("prereq"),
             "status": "In Progress"}]
weeks = plan[-1]["end"] if plan else 0

# ---------------------------------------------------------------- sidebar
st.sidebar.markdown(ui.brand(), unsafe_allow_html=True)
page = st.sidebar.radio("Navigation", list(PAGES), key="nav", label_visibility="collapsed")
st.sidebar.markdown(ui.user_card(uname, f"{branch} · Year {year}"), unsafe_allow_html=True)
if st.sidebar.button("Log out"):
    ss.clear()
    st.rerun()

ui.page_header(f"Welcome back, {uname.split()[0]}" if page == "Dashboard" else page, PAGES[page])


def need_target():
    ui.empty("Choose a target career first", "Your gap analysis, roadmap and tracker are built around a target career.")
    cta("Choose a target career", "Career Recommendations")


# ---------------------------------------------------------------- pages
if page == "Dashboard":
    ui.kpis([("Skills added", len(levels), "Proficient or partial", "layers"),
             ("Target career", career or "Not set", CAREERS[career]["domain"] if career else "Choose one", "target"),
             ("Skills completed", f"{done_n} of {len(need_all)}" if career else "0 of 0", "for your target", "check"),
             ("Time to go", f"{weeks} weeks" if career else "-", f"at {hours} hours per week", "clock")])
    if not career:
        need_target()
    else:
        if learning_gate:
            st.warning(f"Learning checkpoint: your {focus_skill} assessment score is {learning_gate['total_score']}%. First strengthen this skill. Advanced roadmap skills remain locked until you pass its reassessment (60% or higher).")
        left, right = st.columns([3, 2])
        with left:
            ui.card(f'<h4>Career readiness</h4><div class="sub" style="margin-bottom:1rem">{ui.e(career)} · {ui.e(CAREERS[career]["domain"])}</div>'
                    f'<div class="big">{pct}%</div><div class="sub" style="margin:.35rem 0 1rem">of required skills completed</div>'
                    + ui.segbar(counts))
        with right:
            rows = "".join(f'<div class="next"><span class="wk">Weeks {s["start"]}-{s["end"]}</span>'
                           f'<div class="grow"><div class="title" style="font-size:.88rem">{ui.e(s["skill"])}</div>'
                           f'<div class="sub" style="margin:0">{s["hours"]:.0f} hours</div></div></div>' for s in plan[:4])
            ui.card('<h4>Up next</h4><div class="sub" style="margin-bottom:.4rem">The first skills on your roadmap</div>'
                    + (rows or '<div class="sub">Every required skill is complete.</div>'))
            cta("Open learning roadmap", "Learning Roadmap")
    if interests or levels or wish:
        ui.section("Top career matches")
        for role, score, why in core.recommend(interests, levels, hours, top=3, background=f"{branch} year {year}", preference=wish):
            ui.match_card(role, CAREERS[role]["domain"], score, why)
        cta("See all recommendations", "Career Recommendations", primary=False)
    elif not career:
        ui.section("Start here")
        cta("Add your skills", "My Skills", primary=False)

elif page == "My Profile":
    with st.container(border=True):
        b = st.text_input("Branch", branch)
        y = st.number_input("Year", 1, 4, year)
        i = st.text_area("Interests (for example: websites, ai, hardware)", interests)
        h = st.slider("Study hours per week", 2, 40, hours)
        kinds = ["Video", "Documentation", "Course"]
        lp = st.selectbox("Preferred learning material", kinds, index=kinds.index(learn),
                          format_func={"Video": "Video tutorials", "Documentation": "Official documentation",
                                       "Course": "Structured online courses"}.get)
        cp = st.text_input("Career preference (optional)", wish)
        if st.button("Save profile", type="primary"):
            core.save_profile(email, branch=b, academic_year=y, interests=i, weekly_hours=h, learning_pref=lp, career_preference=cp)
            st.success("Profile saved.")

elif page == "My Skills":
    st.markdown("Add skills, choose your current level, and verify your knowledge through a timed assessment.")
    with st.container(border=True):
        skill_text = st.text_input("Add a skill", placeholder="For example: Python, HTML, CSS", key="new_skill_name")
        parsed = core.analyze_skills(skill_text) if skill_text.strip() else {"direct": [], "unknown": []}
        recognised = list(dict.fromkeys(x["skill"] for x in parsed["direct"]))
        if recognised:
            st.caption("Recognised skill: " + ", ".join(recognised))
        if parsed["unknown"]:
            st.caption("Not recognised: " + ", ".join(parsed["unknown"]))

    ui.section("My Skills")
    all_skill_names = sorted(set(levels) | {x["skill_name"] for x in recent_assessments} | set(recognised))
    if not all_skill_names:
        ui.empty("No skills added yet", "Enter a skill above to make its assessment available.", "layers")
    for skill in all_skill_names:
        history = assessment.history(email, skill)
        latest = history[0] if history else None
        status = assessment.skill_status(email, skill)
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            c1.markdown(f"**{skill}**")
            c1.caption("Current level: " + str(status.get("proficiency_level") or "Not assessed"))
            if latest and latest["status"] == "Submitted":
                c2.metric("Latest score", f"{latest['total_score']:.1f}%")
                st.write(f"Result: **{latest.get('verification_status') or 'Not verified'}** · Level: **{latest.get('proficiency') or '—'}**")
            elif latest and latest["status"] == "In Progress":
                c2.info("Assessment in progress")
            else:
                c2.caption("Test available")
            if latest and latest["status"] == "In Progress":
                if st.button("Resume Assessment", key=f"resume_{skill}"):
                    ss.active_assessment_id = latest["assessment_id"]
                    st.rerun()
            else:
                level = st.selectbox("What is your current level?", ["Beginner", "Basic", "Intermediate", "Advanced"], key=f"level_{skill}")
                learning_state = assessment.learning_status(email, skill)
                post_history = [x for x in history if x["assessment_type"] == "Post-Learning Assessment 2" and x["status"] == "Submitted"]
                if learning_state.get("status") == "Completed" and not post_history:
                    if st.button("Take Assessment 2 · Post-learning", key=f"post_ass_{skill}", type="primary"):
                        begin_assessment(skill, level, "Post-Learning Assessment 2")
                        st.rerun()
                else:
                    kind = "Reassessment" if history else "Initial Verification"
                    button_label = "Take Retest" if history else "Take Assessment"
                    if st.button(button_label, key=f"take_{skill}", type="primary"):
                        begin_assessment(skill, level, kind)
                        st.rerun()
                if learning_state.get("status") == "Completed" and post_history:
                    st.caption("Post-learning Assessment 2 submitted. Latest result is used to update your skill level and roadmap.")

    st.divider()
    ui.section("Test available")
    st.caption("Select a skill and click Take Assessment. The 20-minute countdown starts only then. Each test has 10 MCQs and 3 written questions.")
    active_id = ss.get("active_assessment_id")
    if active_id:
        attempt = assessment.get(active_id, email)
        if not attempt:
            st.error("Assessment could not be loaded.")
            ss.active_assessment_id = None
        elif attempt["status"] == "Submitted":
            st.success("Test submitted. This attempt is locked.")
            st.metric("Score", f"{attempt['total_score']:.1f}%")
            st.write(f"Current level: **{attempt['proficiency']}**")
            st.write(f"Verification: **{attempt['verification_status']}**")
            ss.active_assessment_id = None
        else:
            @st.fragment(run_every="1s")
            def render_timed_test():
                current = assessment.get(active_id, email)
                if not current or current["status"] != "In Progress":
                    st.info("This assessment is already submitted.")
                    return
                from datetime import datetime, timezone
                deadline = datetime.fromisoformat(current["deadline_at"])
                remaining = max(0, int((deadline - datetime.now(timezone.utc)).total_seconds()))
                with st.container(key="assessment_timer", border=True):
                    timer_left, timer_right = st.columns([3, 1])
                    with timer_left:
                        st.markdown(f"**{current['skill_name']} · {current.get('level', 'Beginner')} assessment**")
                        st.caption("Time remaining · 20-minute test")
                    with timer_right:
                        st.markdown(f"<div class='assessment-clock'>{remaining // 60:02d}:{remaining % 60:02d}</div>", unsafe_allow_html=True)
                    st.progress(max(0.0, min(1.0, 1 - remaining / assessment.LIMIT_SECONDS)))
                if remaining <= 0:
                    for i in range(len(current["questions"]["mcq"])):
                        value = ss.get(f"ass_{active_id}_m{i}")
                        if value is not None:
                            assessment.save_answer(active_id, email, f"m{i}", value)
                    for i in range(len(current["questions"]["theory"])):
                        assessment.save_answer(active_id, email, f"t{i}", ss.get(f"ass_{active_id}_t{i}", ""))
                    assessment.submit(active_id, email, auto=True)
                    st.rerun()
                st.markdown("### Part A · Multiple-choice questions")
                st.caption("Choose one answer for each question.")
                for i, q in enumerate(current["questions"]["mcq"]):
                    previous = current["answers"].get(f"m{i}")
                    with st.container(key=f"assessment_q_{active_id}_{i}", border=True):
                        st.markdown(f"<div class='assessment-q-meta'>QUESTION {i+1:02d} <span>{q.get('topic','CORE CONCEPT').upper()}</span></div>", unsafe_allow_html=True)
                        st.markdown(f"<div class='assessment-question'>{q['q']}</div>", unsafe_allow_html=True)
                        st.radio("Select your answer", list(range(len(q["options"]))),
                                 format_func=lambda n, opts=q["options"]: opts[n],
                                 index=previous if isinstance(previous, int) else None,
                                 key=f"ass_{active_id}_m{i}", label_visibility="collapsed")
                st.markdown("### Part B · Written questions")
                st.caption("Explain in your own words. Include a short example wherever possible.")
                for i, q in enumerate(current["questions"]["theory"]):
                    with st.container(key=f"assessment_written_{active_id}_{i}", border=True):
                        st.markdown(f"<div class='assessment-q-meta'>WRITTEN RESPONSE {i+1:02d}</div>", unsafe_allow_html=True)
                        st.markdown(f"<div class='assessment-question'>{q['q']}</div>", unsafe_allow_html=True)
                        st.text_area("Your answer", value=current["answers"].get(f"t{i}", ""),
                                     key=f"ass_{active_id}_t{i}", height=130,
                                     placeholder="Write your explanation here...")
                if st.button("Submit Test", type="primary", key=f"submit_{active_id}"):
                    submit_active_assessment(active_id, current)
                    st.rerun()
            render_timed_test()
elif page == "Career Recommendations":
    if interests or levels or wish:
        for d in core.recommend_detailed(interests, levels, hours, background=f"{branch} year {year}", preference=wish):
            ui.match_card(d["role"], d["domain"], d["score"], d["short_reason"])
            with st.expander(f"Why {d['role']}? See how the {d['score']}% was calculated"):
                ui.explain_panel(d)
    else:
        ui.empty("No recommendations yet", "Add interests in My Profile or skills in My Skills to see ranked suggestions, or choose a career below.")
    ui.section("Set your target career")
    with st.container(border=True):
        roles = list(CAREERS)
        pick = st.selectbox("Target career", roles, index=roles.index(career) if career else 0,
                            format_func=lambda r: f'{r} ({CAREERS[r]["domain"]})')
        if st.button("Set as my target", type="primary"):
            core.set_target(email, pick, levels, hours)
            st.success(f"Target set to {pick}.")
            st.write("Transferable skills you already have: " + (", ".join(core.transferable(pick, levels)) or "none yet"))
            cta("Open learning roadmap", "Learning Roadmap")

elif page == "Career Comparison":
    roles = list(CAREERS)
    with st.container(border=True):
        picks = st.multiselect("Careers to compare (choose 2 to 4)", roles, default=roles[:2], max_selections=4)
    if len(picks) < 2:
        ui.empty("Choose at least two careers", "Pick two to four careers above to compare them using your own skills and interests.", "flask")
    else:
        cmp = core.compare_careers(picks, levels, hours, interests, f"{branch} year {year}", wish)
        df = pd.DataFrame([{"Career": c["role"], "Match %": c["match"], "Skill compatibility %": c["compatibility"],
                            "Skills to learn": len(c["missing"]) + len(c["partial"]), "Learning hours": c["hours"],
                            "Weeks": c["weeks"]} for c in cmp["careers"]])
        st.dataframe(df, hide_index=True)
        st.caption(f"Weeks assume {hours} study hours per week. Match % is the hybrid recommendation score; skill compatibility is the "
                   "importance-weighted share of required skills you already have.")
        for col, c in zip(st.columns(len(picks)), cmp["careers"]):
            with col:
                seq = "".join(f'<div class="sub">{n}. {ui.e(s)}</div>' for n, s in enumerate(c["sequence"], 1)) or '<div class="sub">Nothing left to learn.</div>'
                reqs = "".join(ui.chip(f"{s} ({w})") for s, w in c["requirements"])
                ui.card(f'<h4>{ui.e(c["role"])}</h4><div class="sub">{ui.e(c["domain"])} · {c["match"]}% match</div>'
                        f'<div class="sec" style="margin:.8rem 0 .2rem">Skills you have</div>{ui.chips(c["acquired"], "Existing", "None yet")}'
                        f'<div class="sec" style="margin:.8rem 0 .2rem">Partly learned</div>{ui.chips(c["partial"], "Partial", "None")}'
                        f'<div class="sec" style="margin:.8rem 0 .2rem">Missing</div>{ui.chips(c["missing"], "Missing", "None")}'
                        f'<div class="sec" style="margin:.8rem 0 .2rem">Recommended learning sequence</div>{seq}'
                        f'<div class="sec" style="margin:.8rem 0 .2rem">Career requirements (importance)</div>{reqs}')
        ui.section("What overlaps")
        ui.card('<h4>To learn for every selected career</h4><div style="margin-top:.5rem">' + ui.chips(cmp["shared_to_learn"], "Not Started", "Nothing in common") + "</div>")
        for col, (role, items) in zip(st.columns(len(picks)), cmp["unique_to_learn"].items()):
            with col:
                ui.card(f"<h4>Only for {ui.e(role)}</h4><div style=\"margin-top:.5rem\">" + ui.chips(items, "Not Started", "Nothing extra") + "</div>")
        with st.expander("Why does each career score this way?"):
            for c in cmp["careers"]:
                st.markdown(f"**{c['role']}**")
                ui.explain_panel(c["explanation"])

elif not career:
    need_target()

elif page == "Skill Gap Analysis":
    status = {s: {"Known": "Existing", "Partial": "Partial"}.get(levels.get(s), "Missing") for s in need_all}
    df = pd.DataFrame({"Skill": list(status), "Status": list(status.values()),
                       "Priority": [core.priority(career, s) for s in status],
                       "Reason": [core.explain_gap(career, s, levels.get(s)) for s in status]})
    palette = alt.Scale(domain=["Existing", "Partial", "Missing"], range=[GREEN, AMBER, RED])
    ui.card(f'<h4>{ui.e(career)}</h4><div class="sub">{len(need_all)} required skills: '
            f'{(df.Status == "Existing").sum()} existing, {(df.Status == "Partial").sum()} partial, {(df.Status == "Missing").sum()} missing.</div>')
    st.altair_chart(alt.Chart(df).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=56)
                    .encode(x=alt.X("Status", sort=["Existing", "Partial", "Missing"], axis=alt.Axis(labelAngle=0, title=None)),
                            y=alt.Y("count()", title="Skills"), color=alt.Color("Status", scale=palette, legend=None))
                    .properties(height=220))
    for st_name in ("Missing", "Partial", "Existing"):
        group = df[df.Status == st_name]
        if len(group):
            ui.card(f'<h4>{st_name} ({len(group)})</h4><div style="margin-top:.5rem">'
                    + "".join(ui.chip(x, st_name) for x in group.Skill) + "</div>")
    cg = core.classify_gap(career, levels)
    ui.section("Gap classification")
    for title, key, status in (("Acquired skills", "acquired", "Existing"), ("Partially acquired skills", "partial", "Partial"),
                               ("Missing skills", "missing", "Missing")):
        ui.card(f'<h4>{title} ({len(cg[key])})</h4><div style="margin-top:.5rem">'
                + ui.chips([r["skill"] for r in cg[key]], status, "None") + "</div>")
    extra = cg["recommended_additional"]
    ui.card(f'<h4>Recommended additional skills ({len(extra)})</h4><div class="sub">Optional: not required for {ui.e(career)}, but they build on or sit next to it.</div>'
            '<div style="margin-top:.5rem">' + ui.chips([r["skill"] for r in extra], None, "None") + "</div>")
    for r in extra:
        st.caption(f'{r["skill"]}: {r["reason"]}')
    related = [r for r in cg["missing"] if r["related_held"]]
    if related:
        with st.expander("Related skills you already hold (shown for context, not counted as proficiency)"):
            for r in related:
                st.write(f'**{r["skill"]}** (missing): related to {", ".join(r["related_held"])}')
    ui.section("Details")
    st.dataframe(df.sort_values("Status"), hide_index=True)
    cta("Open learning roadmap", "Learning Roadmap")

elif page == "Learning Roadmap":
    if learning_gate:
        st.warning(f"Your {focus_skill} assessment score was {learning_gate['total_score']}%. You have not demonstrated the required foundation yet, so advanced skills are temporarily locked.")
        roadmap_steps = plan
    else:
        roadmap_steps = plan
    prog = core.roadmap_progress(career, levels, hours) if not learning_gate else {"hours_remaining": plan[0]["hours"], "hours_done": 0}
    ui.card(f'<h4>{ui.e(career)}</h4><div class="sub" style="margin-bottom:.9rem">'
        f'{done_n} of {len(need_all)} skills verified · about {prog["hours_remaining"]:.0f} learning hours left · '
        f'roadmap version {core.save_version(email, career, roadmap_steps)}</div>' + ui.segbar(counts))
    first, second = CAREERS[career]["projects"]
    if not roadmap_steps:
        ui.empty("Roadmap complete", "You have every skill this career requires.", "check")
    for n, step in enumerate(roadmap_steps):
        s = step["skill"]
        with st.expander(f"Weeks {step['start']}-{step['end']}: {s} ({step['hours']:.0f} h)", expanded=(n == 0)):
            st.write(step["why"])
            video = learning.video_for(s)
            if video:
                video_id, video_title, channel = video
                saved = core.video_progress(email, s, video_id)
                st.markdown(f"**Recommended video · {video_title}**")
                st.caption(f"Source: {channel} · Watch at least 90% to mark this video complete.")
                event = learning.player(video_id, saved["watched_seconds"], key=f"yt_{email}_{s}_{video_id}")
                if isinstance(event, dict) and event.get("video_id") == video_id:
                    core.save_video_progress(email, s, video_id, event.get("watched_seconds", 0),
                                             event.get("duration_seconds", 0), event.get("completed", False))
                    saved = core.video_progress(email, s, video_id)
                st.progress(min(1.0, saved["watched_seconds"] / max(1, saved["duration_seconds"])))
                st.caption(("Video completed" if saved["completed"] else
                            f'Watched {saved["watched_seconds"]//60} min of {max(1,saved["duration_seconds"])//60} min · not yet complete'))
            else:
                st.info("A curated embedded video is not available for this skill yet. Use the topic-specific YouTube search below.")
                st.link_button("Find free YouTube tutorials", learning.search_url(s))
            course = learning.course_for(s)
            if course:
                st.markdown(f"**Free structured course:** [{course[0]}]({course[1]})")
            else:
                st.markdown(f"**Free course search:** [Explore {s} courses](https://www.coursera.org/search?query={s.replace(' ', '%20')})")
            st.markdown("**Additional resources**")
            for kind, url in sorted(core.resources(s).items(), key=lambda x: x[0] != learn):
                if kind not in ("Video", "Course"):
                    st.markdown(f"- [{kind}]({url})")
            st.write(f"**Practical task:** use {s} in '{first if n < len(roadmap_steps) / 2 else second}'.")
            st.caption("Video completion tracks learning engagement only. Skill proficiency is counted as complete only after assessment verification.")
            learning_state = assessment.learning_status(email, s)
            post_history = [x for x in assessment.history(email, s) if x["assessment_type"] == "Post-Learning Assessment 2"]
            if learning_state.get("status") != "Completed":
                if st.button(f"I have completed the learning roadmap for {s}", key=f"learn_done_{s}", type="primary"):
                    assessment.mark_learning_complete(email, s)
                    st.success("Learning checkpoint saved. Assessment 2 is now available in My Skills.")
                    st.rerun()
            elif not any(x["status"] == "Submitted" for x in post_history):
                st.success("Learning checkpoint completed · Assessment 2 is ready.")
                level_now = assessment.skill_status(email, s).get("proficiency_level") or "Beginner"
                st.button(f"Start Assessment 2 for {s}", key=f"start_post_{s}", type="primary",
                          on_click=begin_post_learning_assessment, args=(s, level_now))
            else:
                latest_post = post_history[0]
                st.info(f"Assessment 2 result: {latest_post['total_score']:.1f}% · {latest_post.get('verification_status') or 'Result saved'}")
            with st.expander("How this checkpoint works"):
                st.write("Finish the recommended video/course and practical task, then mark the learning checkpoint complete. Assessment 2 uses a separate post-learning question set. Your score and weak topics are used to refresh the roadmap.")
    ui.section("Practice projects")
    known = sum(levels.get(s) == "Known" for s in CAREERS[career]["skills"])
    beginner = known < len(CAREERS[career]["skills"]) / 2
    ui.card(f'<h4>Recommended for your level</h4><div class="sub">{ui.e(first if beginner else second)}</div>')
    cta("Review progress", "Progress Tracker", primary=False)

else:  # Progress Tracker
    ring = alt.Scale(domain=["Completed", "In Progress", "Not Started"], range=[GREEN, AMBER, SLATE])
    left, right = st.columns([2, 3])
    with left:
        st.altair_chart(alt.Chart(pd.DataFrame({"Status": list(states.values())})).mark_arc(innerRadius=60, cornerRadius=3)
                        .encode(theta="count()", color=alt.Color("Status:N", scale=ring, legend=None)).properties(height=220))
    with right:
        ui.card(f'<h4>{ui.e(career)}</h4><div class="big" style="margin:.7rem 0 .3rem">{pct}%</div>'
                f'<div class="sub" style="margin-bottom:1rem">{done_n} of {len(need_all)} required skills completed</div>' + ui.segbar(counts))
    cols = st.columns(3)
    for col, key in zip(cols, ("Completed", "In Progress", "Not Started")):
        names = sorted(s for s, v in states.items() if v == key)
        with col:
            ui.card(f'<h4>{key} ({len(names)})</h4><div style="margin-top:.5rem">'
                    + ("".join(ui.chip(x, key) for x in names) or '<span class="sub">None</span>') + "</div>")
    done = sorted(s for s in need_all if levels.get(s) == "Known")
    if done:
        with st.expander(f"Move a completed skill back ({len(done)})"):
            for s in done:
                new = st.selectbox(s, OPTS, index=2, key=f"done_{s}")
                if new != "Completed":  # progress can be moved back; the roadmap is recalculated
                    core.log_progress(email, s, new)
                    st.rerun()
    st.divider()
    ui.section("Learning activity · video progress")
    st.caption("Video watch progress is tracked separately from verified skill proficiency. Watching a video alone does not mark a skill as mastered.")
    for step in plan:
        s = step["skill"]
        video = learning.video_for(s)
        if video:
            vid, title, channel = video
            vp = core.video_progress(email, s, vid)
            status_text = "Completed" if vp["completed"] else "In progress" if vp["watched_seconds"] else "Not started"
            st.write(f"**{s}** · {title} — {status_text}")
            st.progress(min(1.0, vp["watched_seconds"] / max(1, vp["duration_seconds"])))
    st.caption("Skill completion above continues to depend on assessment verification, not self-reported status or video views.")
    cta("Open learning roadmap", "Learning Roadmap", primary=False)
