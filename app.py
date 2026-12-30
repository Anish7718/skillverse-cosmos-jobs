import os
import streamlit as st
import demo_store as demo
import cosmos_store as cs

st.set_page_config(page_title="RR Skillverse Careers", page_icon="💼", layout="wide")
st.title("💼 RR Skillverse Careers · Job Board")
st.caption("M5 · Document database, partition keys, candidate matching and request units")

mode = st.sidebar.radio("Data mode", ["Demo mode (offline)", "Azure Cosmos DB"])
if mode.startswith("Demo"):
    if "demo_jobs" not in st.session_state:
        st.session_state.demo_jobs, st.session_state.demo_profiles = demo.load_data()
    jobs = st.session_state.demo_jobs
    profiles = st.session_state.demo_profiles
    st.sidebar.success("Offline demo · no Azure credentials required")
    st.sidebar.caption("RU figures in Demo mode are illustrative estimates, not measured Azure charges.")
    containers = None
else:
    try:
        settings = cs.get_settings()
        containers = cs.get_containers(settings)
        jobs, profiles = None, None
        st.sidebar.success("Connected using your Azure identity")
    except Exception as exc:
        st.error("Azure connection failed. Check .env, `az login`, RBAC role and network access.")
        st.code(cs.friendly_error(exc))
        st.stop()

if "ru_log" not in st.session_state:
    st.session_state.ru_log = []

def log(operation, ru, count):
    st.session_state.ru_log.append({"operation": operation, "items returned": count, "RU": round(float(ru), 2)})

tabs = st.tabs(["1 · Documents", "2 · Three ways to read", "3 · Match and apply", "4 · RU meter"])

with tabs[0]:
    st.subheader("Flexible JSON documents")
    if mode.startswith("Demo"):
        st.metric("Jobs", len(jobs))
        st.metric("Candidate profiles", len(profiles))
        st.dataframe(demo.field_report(jobs), hide_index=True, use_container_width=True)
        selected = st.selectbox("Inspect a job", jobs, format_func=lambda x: f"{x['id']} · {x['title']} · {x['city']}")
        st.json(selected)
        st.info("Demo data is loaded from data/jobs.json and data/profiles.json.")
    else:
        st.info("Azure mode reads the live Cosmos DB containers.")
        if st.button("Load seed data into Azure", type="primary"):
            try:
                summary = cs.load_all(containers)
                for name, s in summary.items():
                    st.success(f"{name}: {s['items']} items · {s['total_ru']} RU")
                    log(f"Seed {name}", s["total_ru"], s["items"])
            except Exception as exc:
                st.error(cs.friendly_error(exc))
        seed = cs.read_seed(cs.JOBS)
        left, right = st.columns(2)
        with left:
            pick = st.selectbox("Inspect a job", seed, format_func=lambda x: f"{x['id']} · {x['title']} · {x['city']}")
            st.json(pick)
        with right:
            st.dataframe(cs.field_report(seed), hide_index=True, use_container_width=True)

with tabs[1]:
    st.subheader("Compare three read patterns")
    city = st.selectbox("City / partition key", sorted({j["city"] for j in (jobs if jobs is not None else cs.read_seed(cs.JOBS))}))
    skill = st.selectbox("Skill", sorted({s for j in (jobs if jobs is not None else cs.read_seed(cs.JOBS)) for s in j["skills"]}))
    col1, col2 = st.columns(2)
    with col1:
        job_id = st.text_input("Point-read job ID", "J001")
        point_city = st.text_input("Point-read city", "Remote")
        if st.button("Run point read"):
            if mode.startswith("Demo"):
                item, ru = demo.point_read(jobs, job_id, point_city)
            else:
                item, ru = cs.point_read(containers[cs.JOBS], job_id, point_city)
            log("Point read", ru, 1 if item else 0)
            st.write("Found" if item else "Not found")
            if item: st.json(item)
            st.metric("Request charge (RU)" if not mode.startswith("Demo") else "Illustrative RU", ru)
    with col2:
        if st.button("Run single-partition query"):
            if mode.startswith("Demo"):
                rows, ru = demo.jobs_in_city(jobs, city, skill)
            else:
                rows, ru = cs.jobs_in_city(containers[cs.JOBS], city, skill)
            log("Single-partition query", ru, len(rows))
            st.metric("Results", len(rows)); st.metric("RU (actual)" if not mode.startswith("Demo") else "Illustrative RU", ru)
            st.dataframe(rows, hide_index=True, use_container_width=True)
    if st.button("Run cross-partition query"):
        if mode.startswith("Demo"):
            rows, ru = demo.jobs_anywhere(jobs, skill)
        else:
            rows, ru = cs.jobs_anywhere(containers[cs.JOBS], skill)
        log("Cross-partition query", ru, len(rows))
        st.metric("Results", len(rows)); st.metric("RU (actual)" if not mode.startswith("Demo") else "Illustrative RU", ru)
        st.dataframe(rows, hide_index=True, use_container_width=True)
    st.caption("A city-filtered query targets one /city partition; a query without city fans out across partitions.")

with tabs[2]:
    st.subheader("Candidate matching and applications")
    source_profiles = profiles if mode.startswith("Demo") else cs.read_seed(cs.PROFILES)
    profile = st.selectbox("Candidate", source_profiles, format_func=lambda p: f"{p['name']} · {p['headline']}")
    if st.button("Find matching jobs", type="primary"):
        if mode.startswith("Demo"):
            rows, ru = demo.matches_for(jobs, profiles, profile["id"])
        else:
            rows, ru = cs.matches_for(containers, profile["id"])
        st.session_state.match_rows = rows
        st.session_state.match_profile_id = profile["id"]
        log("Candidate matching", ru, len(rows))
        st.metric("Matching jobs", len(rows)); st.metric("Illustrative RU" if mode.startswith("Demo") else "RU", ru)
    rows = st.session_state.get("match_rows", [])
    if rows and st.session_state.get("match_profile_id") == profile["id"]:
        st.dataframe(rows, hide_index=True, use_container_width=True)
        choice = st.selectbox("Select a job to apply", rows, format_func=lambda j: f"{j['id']} · {j['title']} · {j['city']}")
        if st.button("Apply to selected job"):
            try:
                if mode.startswith("Demo"):
                    added = demo.apply(jobs, profiles, profile["id"], choice["id"])
                    ru = 1.5
                else:
                    result = cs.apply(containers, profile["id"], choice["id"], choice["city"])
                    added, ru = result["new_application"], result["ru"]
                log("Apply" if added else "Already applied", ru, 1)
                st.success("Application recorded." if added else "Already applied — no duplicate created.")
            except Exception as exc:
                st.error(demo_error if False else cs.friendly_error(exc))

with tabs[3]:
    st.subheader("Session RU meter")
    if st.session_state.ru_log:
        st.dataframe(st.session_state.ru_log, hide_index=True, use_container_width=True)
        st.metric("Total RU", round(sum(x["RU"] for x in st.session_state.ru_log), 2))
    else:
        st.info("Run operations in the other tabs to populate the meter.")
    if mode.startswith("Demo"):
        st.warning("Demo RU values are simulated for learning. Switch to Azure mode to measure real Cosmos DB request charges.")
    if st.button("Clear session meter"):
        st.session_state.ru_log = []
        st.rerun()
