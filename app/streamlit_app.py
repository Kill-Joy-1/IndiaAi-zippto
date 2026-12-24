"""Zippto Night Owl.  Run with:  streamlit run app/streamlit_app.py"""
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon=":material/dark_mode:", layout="wide")
st.navigation([
    st.Page("page_settle.py", title="Settle it", icon=":material/balance:", default=True),
    st.Page("page_dashboard.py", title="Dashboard", icon=":material/bar_chart:"),
    st.Page("page_experiment.py", title="Experiment", icon=":material/science:"),
    st.Page("page_forecast.py", title="Forecast", icon=":material/trending_up:"),
    st.Page("page_ask.py", title="Ask the data", icon=":material/chat:"),
    st.Page("page_answers.py", title="Answers and data", icon=":material/checklist:"),
]).run()
