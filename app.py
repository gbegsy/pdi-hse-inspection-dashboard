from base64 import b64encode
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import html

APP_DIR = Path(__file__).parent

def data_url(name):
    encoded = b64encode((APP_DIR / name).read_bytes()).decode("ascii")
    return f"data:text/javascript;base64,{encoded}"


st.set_page_config(page_title="PDi HSE Inspection Dashboard", layout="wide")
st.markdown(
    "<style>.stMainBlockContainer{padding:3.75rem 0 0;max-width:none}"
    "iframe{height:calc(100dvh - 3.75rem);min-height:600px}</style>",
    unsafe_allow_html=True,
)

dashboard = (APP_DIR / "dashboard.html").read_text(encoding="utf-8")
dashboard = dashboard.replace("./vendor/jszip.min.js", data_url("jszip.min.js"))
dashboard = dashboard.replace("./vendor/pdf.mjs", data_url("pdf.mjs"))
dashboard = dashboard.replace("./vendor/pdf.worker.mjs", data_url("pdf.worker.mjs"))
html(dashboard, height=850, scrolling=True)
