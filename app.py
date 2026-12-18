import altair as alt
import pandas as pd
import streamlit as st
import core
import ui
from data import CAREERS

SYSTEM_NAME = "AI-Based Personalized Career Recommendation and Dynamic Skill Gap Analysis System"
st.set_page_config(page_title="CareerGuide", layout="wide")
core.init_db()
ui.inject()
if not core.semantic_status()["attempted"]:  # load MiniLM once per server process; the app works without it
    with st.spinner("Loading the MiniLM language model (first start only)..."):
        core.warmup()
ss = st.session_state
OPTS = ["Not Started", "In Progress", "Completed"]
GREEN, AMBER, RED, SLATE = "#0F9D74", "#E0A030", "#D1495B", "#CBD5E1"
PAGES = {
    "Dashboard": "Your career overview: target, progress and what to do next.",
    "My Profile": "Personal and academic details that shape your recommendations and study plan.",
    "My Skills": "Skills you already have and how proficient you are in each.",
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
    with st.container(border=True):
        if st.checkbox("Complete Beginner", value=not levels) and levels:
            if st.button("Clear my skills and start from zero"):
                [core.set_skill(email, s, None) for s in levels]
                st.rerun()
        text = st.text_area("Type skills, for example: JS, ML, pyhton")
        level = st.radio("Level", ["Known", "Partial"], horizontal=True,
                         format_func={"Known": "Proficient", "Partial": "Partially proficient"}.get)
        if st.button("Add skills", type="primary"):
            res = core.analyze_skills(text)
            found, unknown = [d["skill"] for d in res["direct"]], res["unknown"]
            for s in found:
                core.set_skill(email, s, level)
            label = "Proficient" if level == "Known" else "Partially proficient"
            msg = [f"Saved as {label}: {', '.join(found)}."] if found else []
            inferred = [f'"{d["phrase"]}" as {d["skill"]}' for d in res["direct"] if d["method"] != "alias"]
            if inferred:
                msg.append(f"Matched by spelling or meaning: {'; '.join(inferred)}.")
            if unknown:
                msg.append(f"Not recognised: {', '.join(unknown)}. Please check the spelling or try another name.")
            ss.msg = " ".join(msg) or "Please type at least one skill."
            ss.suggestions = [x for x in res["suggested"] if x["skill"] not in levels and x["skill"] not in found]
            st.rerun()
        if "msg" in ss:
            st.info(ss.pop("msg"))
    suggestions = [x for x in ss.get("suggestions", []) if x["skill"] not in levels]
    if suggestions:
        with st.container(border=True):
            st.markdown("**Related skills (suggested, not added).** Related does not mean you have the skill. Tick only the ones you really have.")
            why = {x["skill"]: x["reason"] for x in suggestions}
            picked = st.multiselect("Related skills", list(why), format_func=lambda s: f"{s}: {why[s]}", label_visibility="collapsed")
            c1, c2 = st.columns(2)
            if c1.button("Add selected related skills") and picked:
                for s in picked:
                    core.set_skill(email, s, level)
                ss.pop("suggestions", None)
                ss.msg = f"Saved as {'Proficient' if level == 'Known' else 'Partially proficient'}: {', '.join(picked)}."
                st.rerun()
            if c2.button("Dismiss suggestions"):
                ss.pop("suggestions", None)
                st.rerun()
    ui.section(f"Your skills ({len(levels)})")
    if not levels:
        ui.empty("No skills added yet", "Add the skills you already have to get accurate recommendations and a shorter roadmap.", "layers")
    for s, lv in sorted(levels.items(), key=lambda x: (x[1] != "Known", x[0])):
        label = "Proficient" if lv == "Known" else "Partially proficient"
        c1, c2, c3 = st.columns([4, 3, 2])
        c1.markdown(f'<div class="title" style="padding-top:.45rem">{ui.e(s)}</div>', unsafe_allow_html=True)
        c2.markdown(f'<div style="padding-top:.4rem">{ui.chip(label)}</div>', unsafe_allow_html=True)
        if c3.button(f"Remove {s} ({label})", key=s):
            core.set_skill(email, s, None)
            st.rerun()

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
    prog = core.roadmap_progress(career, levels, hours)
    ui.card(f'<h4>{ui.e(career)}</h4><div class="sub" style="margin-bottom:.9rem">'
            f'{done_n} of {len(need_all)} skills complete · about {prog["hours_remaining"]:.0f} learning hours left '
            f'({prog["hours_done"]} done) · about {weeks} weeks at {hours} hours per week · '
            f'roadmap version {core.save_version(email, career, plan)}</div>' + ui.segbar(counts))
    first, second = CAREERS[career]["projects"]
    if not plan:
        ui.empty("Roadmap complete", "You have every skill this career requires.", "check")
    for n, step in enumerate(plan):
        s = step["skill"]
        with st.expander(f"Weeks {step['start']}-{step['end']}: {s} ({step['hours']:.0f} h)"):
            st.markdown(ui.chip("In Progress" if levels.get(s) == "Partial" else "Not Started"), unsafe_allow_html=True)
            st.write(step["why"])
            st.markdown(" | ".join(f"[{k}]({v})" for k, v in sorted(core.resources(s).items(), key=lambda x: x[0] != learn)))
            st.write(f"Practice project: use {s} in '{first if n < len(plan) / 2 else second}'.")
            now = "In Progress" if levels.get(s) == "Partial" else "Not Started"
            new = st.selectbox("Status", OPTS, index=OPTS.index(now), key=f"st_{s}")
            if new != now:
                core.log_progress(email, s, new)
                core.set_skill(email, s, {"In Progress": "Partial", "Completed": "Known"}.get(new))
                st.rerun()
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
                    core.set_skill(email, s, {"In Progress": "Partial"}.get(new))
                    st.rerun()
    st.caption("Update in-progress and pending skills from the Learning Roadmap.")
    cta("Open learning roadmap", "Learning Roadmap", primary=False)
