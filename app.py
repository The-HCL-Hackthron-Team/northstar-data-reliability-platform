import json

import pandas as pd
import streamlit as st

from src import ai, generate_data, pipeline, recovery, rules


st.set_page_config(page_title="NorthStar Reliability Console", layout="wide")
st.title("NorthStar Data Pipeline Reliability Console")

if not (pipeline.RAW / "pipeline_runs.csv").exists():
    generate_data.main()

if not pipeline.DB.exists() or st.sidebar.button("Reset demo"):
    pipeline.seed_target()
    recovery.AUDIT.unlink(missing_ok=True)
    st.session_state.clear()

incidents = rules.detect_all()

c1, c2, c3 = st.columns(3)
c1.metric("Open incidents", len(incidents))
c2.metric("Critical", sum(i["severity"] == "Critical" for i in incidents))
c3.metric("Records affected", sum(i["affected"] for i in incidents))

st.subheader("Ranked incidents")
st.dataframe(
    pd.DataFrame(incidents)[[
        "incident_id",
        "title",
        "severity",
        "run_id",
        "stage",
        "affected",
        "amount",
        "score",
    ]],
    hide_index=True,
)

with st.expander("Pipeline runs"):
    st.dataframe(pipeline.run_view(), hide_index=True)

iid = st.selectbox("Investigate", [i["incident_id"] for i in incidents])
inc = next(i for i in incidents if i["incident_id"] == iid)

st.write(f"**Rule:** {inc['rule']}")
st.table(pd.DataFrame(inc["evidence"]))
st.caption("Dashboard metrics at risk: revenue, order count, delivery delay")

if st.button("Diagnose"):
    st.session_state[iid] = ai.diagnose(inc)

if iid in st.session_state:
    st.json(st.session_state[iid])

st.subheader("Recovery plan")
st.table(
    pd.DataFrame(
        recovery.PLANS[iid],
        columns=["Purpose", "Precondition", "Expected", "Risk", "Rollback"],
    )
)

if inc["operation"]:
    name = st.text_input("Approver name")
    approved = st.checkbox("I approve this simulation")
    if st.button("Run recovery", disabled=not (approved and name.strip())):
        result = recovery.simulate(iid, name)
        st.success(
            f"{result['status']}: failed records "
            f"{result['before']} to {result['after']}"
        )
else:
    st.warning("Manual action only. Automation is not allowed for payment corrections.")

st.subheader("Audit trail and scorecard")
if recovery.AUDIT.exists():
    records = [
        json.loads(line)
        for line in recovery.AUDIT.read_text(encoding="utf-8").splitlines()
    ]
    st.dataframe(pd.DataFrame(records), hide_index=True)
