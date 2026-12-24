"""The 12 answers with their queries, plus the data-quality and margin write-ups."""
import re

import streamlit as st

from common import ROOT

st.title("Answers and data")
doc = lambda name: (ROOT / "docs" / name).read_text()
t1, t2, t3, t4 = st.tabs(["12 answers", "Data quality", "Unit economics", "AI log"])
with t1:
    table, queries = doc("answers.md").split("## Queries")
    table = re.sub(r" `\w+` \| \[q\d+\.sql\]\([^)]*\) \|", "", table).replace(" Column | Query |", "").replace("|---|---|---|---|---|", "|---|---|---|")
    st.markdown(table.split("\n", 2)[2], unsafe_allow_html=True)
    st.subheader("Queries")
    for part in queries.split("### ")[1:]:
        name, body = part.split("\n", 1)
        with st.expander(name):
            st.code(body.strip().removeprefix("```sql").removesuffix("```").strip(), language="sql")
for tab, name in ((t2, "data_quality.md"), (t3, "unit_economics.md"), (t4, "ai_log.md")):
    with tab:
        st.markdown(doc(name).split("\n", 1)[1].replace("\n## ", "\n#### "))
