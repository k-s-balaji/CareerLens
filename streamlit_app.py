# ThreadPoolExecutor lets the API call run in the background while we show the steps
from concurrent.futures import ThreadPoolExecutor
# os is used to read the API_URL setting
import os
# time is used for the short pause between the progress lines
import time

# pandas builds the tables
import pandas as pd
# requests calls our FastAPI backend
import requests
# streamlit builds the screen
import streamlit as st

# helpers for the table, the filter and the colors (they live in app/table.py)
from app.table import (
    EXPERIENCE_CHOICES,
    SCREEN_COLUMNS,
    TABLE_COLUMNS,
    role_dot,
    filter_by_experience,
    pick_jobs,
    screen_rows,
    table_rows,
)

# address of the backend, it can be changed with an environment variable
API_URL = os.environ.get("API_URL", "http://localhost:8000")

# page title, icon and wide layout
st.set_page_config(page_title="CareerLens: A resume-based job finder", page_icon="🔍", layout="wide")

# big page title and the small line under it
st.title("🔍 CareerLens: A resume-based job finder")
st.caption("Upload your resume to discover roles ranked by readiness, identify skill gaps, and see what to learn next.")

# Compact input bar
with st.container(border=True):
    # a form, so pressing Enter in the roles box does the same as clicking Analyze
    with st.form("analyze_form", border=False):
        # three columns: resume upload, roles box, Analyze button (the button sits at the bottom, level with the boxes)
        in_col1, in_col2, in_col3 = st.columns([2, 2, 1], vertical_alignment="bottom")
        # first column holds the upload box
        with in_col1:
            # the user picks a PDF or TXT resume here
            resume_file = st.file_uploader("1. Upload your resume (PDF or TXT)", type=["pdf", "txt"])
        # second column holds the roles box
        with in_col2:
            # the user can type roles, or leave it empty
            roles = st.text_input(
                "2. Target roles (optional)",
                "",
                placeholder="e.g. data analyst, python developer (leave blank to match from resume)",
            )
        # third column holds the button
        with in_col3:
            # True only in the run right after the click or the Enter key
            analyze_clicked = st.form_submit_button("Analyze", type="primary", width="stretch")

# runs only when the button was clicked
if analyze_clicked:
    # no file means we cannot start
    if resume_file is None:
        # ask the user to upload first
        st.warning("Please upload your resume first.")
    # we have a file, so start the analysis
    else:
        # the form values we send to the API
        data = {
            "roles": roles,
            "refresh": "false",
            "use_model": "false",
        }
        # reply stays None if the API cannot be reached
        reply = None
        # a progress box that shows the steps
        with st.status("Analyzing your resume...", expanded=True) as status:
            # read the file bytes here, before the background work starts
            resume_bytes = resume_file.getvalue()
            # one background worker, so the API call runs while the lines appear
            with ThreadPoolExecutor(max_workers=1) as pool:
                # start the API call in the background
                future = pool.submit(
                    requests.post,
                    API_URL + "/analyze",
                    files={"resume": (resume_file.name, resume_bytes)},
                    data=data,
                    timeout=1800,
                )
                # step 1 message
                st.write("📄 Reading your resume")
                # wait a little so the user can see it
                time.sleep(0.7)
                # step 2 message
                st.write("🔎 Finding live jobs and matching your skills")
                # wait a little again
                time.sleep(0.7)
                # step 3 message
                st.write("📊 Ranking the best matches for you")
                # try to get the answer of the API call
                try:
                    # wait here until the API call is finished
                    reply = future.result()
                # the API did not answer
                except requests.RequestException:
                    # turn the progress box red
                    status.update(label="Could not reach the API", state="error")
                # the API answered, now check the status code
                else:
                    # 200 means success
                    if reply.status_code == 200:
                        # step 4 message
                        st.write("✅ Matches are ready")
                        # turn the box green and fold it
                        status.update(label="Analysis complete", state="complete", expanded=False)
                    # any other code means a problem
                    else:
                        # turn the progress box red
                        status.update(label="Analysis failed", state="error")
        # the API could not be reached
        if reply is None:
            # show the error
            st.error("Cannot reach the API. Is it running?")
            # stop drawing the page
            st.stop()
        # the API answered with an error code
        if reply.status_code != 200:
            # try to read the error message from the API
            try:
                # use the detail text the API sent
                message = reply.json().get("detail", "Something went wrong")
            # the reply was not JSON
            except ValueError:
                # use a simple message with the status code
                message = "The API failed with status " + str(reply.status_code) + ". Check the api log for the error."
            # show the message
            st.error(message)
            # stop drawing the page
            st.stop()
        # keep the result so it stays on screen after the next click
        st.session_state["result"] = reply.json()

# get the saved result (None if nothing was analyzed yet)
result = st.session_state.get("result")

# nothing analyzed yet, so show the empty state
if not result:
    # three columns for the three steps (a wider gap between the cards)
    step1, step2, step3 = st.columns(3, gap="large")
    # the three steps: (number, title, text)
    steps = [
        ("1", "Upload your resume", "Add a PDF or TXT file. Your skills are found automatically."),
        ("2", "Click Analyze", "Type the roles you want, or leave it empty to match from your resume."),
        ("3", "Get your matches", "See ranked jobs, the skills to learn next and the roles that fit you."),
    ]
    # one bordered box per step, all with the same fixed height
    for column, (number, title, text) in zip((step1, step2, step3), steps):
        with column:
            with st.container(border=True, height=170):
                st.markdown(f"#### {number}. {title}")
                st.write(text)
    # explain what the colored labels mean
    st.caption(
        "Job labels:  🟢 Apply Now = you have 70% or more of the skills  •  "
        "🟡 Quick Upskill = 2 or fewer skills missing  •  "
        "🔴 Long-Term Target = a bigger skill gap or asks for more than 3 years"
    )

# we have a result, so show it
if result:
    # show every note from the API as a warning
    for note in result.get("notes", []):
        st.warning(note)

    # all jobs found
    all_jobs = result.get("jobs", [])
    # how many jobs are in each group
    counts = result.get("counts", {})
    # skill gap advice (can be empty)
    recommendations = result.get("gap_recommendations") or {}
    # skills the user should learn
    to_learn = recommendations.get("add", [])
    # the first skill to learn, or "None"
    top_skill = to_learn[0]["skill"] if to_learn else "None"
    # how many top jobs the advice is based on
    based_on = recommendations.get("based_on", 0)
    # roles that fit the resume
    role_recs = result.get("role_recommendations", [])

    # Top KPI summary strip
    m1, m2, m3, m4 = st.columns(4)
    # total jobs
    m1.metric("Total Matched Jobs", len(all_jobs))
    # jobs in the Apply Now group
    m2.metric("Apply Now", counts.get("Apply Now", 0))
    # jobs in the Quick Upskill group
    m3.metric("Quick Upskill", counts.get("Quick Upskill", 0))
    # the most useful skill to learn
    m4.metric("Top Skill to Learn", top_skill)

    # three tabs, the first one opens by default
    tab_jobs, tab_learn, tab_roles = st.tabs(["💼 Jobs", "🎯 Skills to Learn", "📊 Roles"])

    # ---------- Tab 1: the jobs table ----------
    # fixed-height area that scrolls inside, so the page does not jump when you switch tabs
    with tab_jobs, st.container(height=640, border=False):
        # three columns: filter, short text, download button
        f_col1, f_col2, f_col3 = st.columns([1.2, 2.8, 1.6], vertical_alignment="bottom")
        # first column holds the experience filter
        with f_col1:
            # the user picks an experience range
            exp_filter = st.selectbox("Filter experience", EXPERIENCE_CHOICES, index=0)

        # keep only the jobs that fit the chosen experience
        filtered_jobs = filter_by_experience(all_jobs, exp_filter)
        # shown = jobs to display, found = how many jobs there are
        shown, found, _ = pick_jobs(filtered_jobs, hide_long=False, show_count="All")

        # second column holds the short text
        with f_col2:
            # the user typed roles, so list them
            if result["search_mode"] == "roles":
                st.caption("Roles searched: " + ", ".join(result["roles"]) + f" • Showing {len(shown)} of {found} jobs found")
            # no roles typed
            else:
                st.caption(f"Showing {len(shown)} of {found} jobs found")

        # plain table (no emoji) used only for the CSV file
        csv_text = pd.DataFrame(table_rows(shown), columns=TABLE_COLUMNS).to_csv(index=False)
        # third column holds the download button
        with f_col3:
            # the button is off when there are no jobs
            st.download_button(
                "⬇ Download CSV",
                data=csv_text,
                file_name="careerlens_jobs.csv",
                mime="text/csv",
                width="stretch",
                disabled=not shown,
            )

        # One table for all jobs, sorted by fewest missing skills first
        if shown:
            # show the table with colored groups and a short link
            st.dataframe(
                pd.DataFrame(screen_rows(shown), columns=SCREEN_COLUMNS),
                hide_index=True,
                width="stretch",
                column_config={
                    # fixed widths (in pixels) for the short columns
                    "Title": st.column_config.TextColumn("Title", width=320),
                    "Company": st.column_config.TextColumn("Company", width=210),
                    # no width here, so Missing Skills takes all the space that is left
                    "Missing Skills": st.column_config.TextColumn("Missing Skills"),
                    "Years Asked": st.column_config.NumberColumn("Years Asked", format="%d", width=105),
                    "Group": st.column_config.TextColumn("Group", width=170),
                    # the link shows the short text "Apply ↗"
                    "Link": st.column_config.LinkColumn("Link", display_text="Apply ↗", width=80),
                },
            )
            # explain the colors and the ❗ mark
            st.caption(
                "🟢 Apply Now: 70% or more skills  •  🟡 Quick Upskill: 2 or fewer missing  •  "
                "🔴 Long-Term Target: bigger gap or asks for more than 3 years  •  "
                "❗ = missing skill the job requires"
            )
        # no jobs to show
        else:
            st.info("No jobs to show. Try changing the experience filter, or type a role you want.")

    # ---------- Tab 2: skills to learn ----------
    # fixed-height area that scrolls inside, so the page does not jump when you switch tabs
    with tab_learn, st.container(height=640, border=False):
        # section title
        st.subheader("Skills to Learn Next")
        # small text under the title
        st.caption(f"Top missing skills across your {based_on} best-matching jobs")
        # there are skills to learn
        if to_learn:
            # one row for each skill
            gap_df = pd.DataFrame(
                [
                    {
                        "Skill": item["skill"],
                        "Demand": item["jobs"],
                        "Required": item["essential"],
                        "Optional": item.get("optional", 0),
                    }
                    for item in to_learn
                ]
            )
            # show the skills table
            st.dataframe(
                gap_df,
                hide_index=True,
                width="stretch",
                column_config={
                    "Skill": st.column_config.TextColumn("Skill"),
                    # a bar showing in how many jobs the skill appears
                    "Demand": st.column_config.ProgressColumn(
                        f"Mentioned (of {based_on})",
                        format="%d jobs",
                        min_value=0,
                        max_value=max(based_on, 1),
                    ),
                    "Required": st.column_config.NumberColumn("Required", format="%d"),
                    "Optional": st.column_config.NumberColumn("Optional", format="%d"),
                },
            )
        # no skill gaps
        else:
            st.info("No specific skill gaps stand out across your top-matching jobs.")

    # ---------- Tab 3: roles with a colored dot and a bar ----------
    # fixed-height area that scrolls inside, so the page does not jump when you switch tabs
    with tab_roles, st.container(height=640, border=False):
        # section title
        st.subheader("Roles Based on Your Resume")
        # small text under the title
        st.caption("How closely your resume matches each role by skill percentage")
        # there are roles to show
        if role_recs:
            # go through the roles one by one
            for role in role_recs:
                # keep the percent between 0 and 100
                percent = max(0, min(100, int(role["match_pct"])))
                # one line: colored dot, role name, percent and job count
                st.markdown(f"{role_dot(percent)} **{role['role']}** — {percent}% • {role['jobs']} jobs")
                # the bar under it
                st.progress(percent)
            # explain the dot colors
            st.caption("🟢 70% or more  •  🟠 40% to 69%  •  🔴 below 40%")
        # no roles to show
        else:
            st.info("Upload a resume to see recommended roles.")
