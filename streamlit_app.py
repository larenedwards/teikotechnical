"""Render the interactive cytometry dashboard and its analysis summaries."""

import streamlit as st
from pathlib import Path
import plotly.express as px

from initial_analysis import display_relative_frequency_summary
from statistical_analysis import (
    plot_response_frequency_by_time,
    statistical_conclusions,
)
from subset_analysis import (
    DATABASE_PATH as SUBSET_DATABASE_PATH,
    query_subset_analysis,
)


LOGO_PATH = Path(__file__).resolve().parent / "images" / "Teiko_Logo.jpg"

st.set_page_config(
    page_title="Loblaw Bio Cytometry Dashboard",
    layout="wide",
)

with st.sidebar:
    st.title("Loblaw Bio Cytometry Dashboard")
    logo_column, subtitle_column = st.columns([1, 2])
    logo_column.image(str(LOGO_PATH), width=96)
    subtitle_column.subheader("Laren Edwards Teiknical Interview")
    st.subheader("Population Frequency Plot Filters")
    time_from_treatment_start = st.selectbox(
        "Time from treatment start",
        options=("14", "7", "0"),
    )
    condition = st.selectbox(
        "Condition",
        options=("melanoma", "carcinoma", "healthy"),
    )
    treatment = st.selectbox(
        "Treatment",
        options=("miraclib", "phauximab"),
    )
    sample_type = st.selectbox(
        "Sample type",
        options=("PBMC", "WB"),
    )
    st.subheader("Subpopulation Filters")
    subpopulation_timepoint = st.selectbox(
        "Time from treatment start",
        options=("0", "7", "14"),
        key="subpopulation_timepoint",
    )
    subpopulation_condition = st.selectbox(
        "Condition",
        options=("melanoma", "carcinoma", "healthy"),
        key="subpopulation_condition",
    )
    subpopulation_treatment = st.selectbox(
        "Treatment",
        options=("miraclib", "phauximab"),
        key="subpopulation_treatment",
    )
    subpopulation_sample_type = st.selectbox(
        "Sample type",
        options=("PBMC", "WB"),
        key="subpopulation_sample_type",
    )

st.subheader("Population Relative Frequency Data")
st.caption(
    "All samples and their relative frequencies across the five cell populations"
)
summary = display_relative_frequency_summary()
st.dataframe(summary, height=400, width="stretch", hide_index=True)

population_filter_description = (
    f"{sample_type} samples from {condition} patients treated with {treatment}"
)
st.subheader(f"Population Frequency after {time_from_treatment_start} days")
st.caption(population_filter_description)
figure = plot_response_frequency_by_time(
    time_from_treatment_start=time_from_treatment_start,
    condition=condition,
    treatment=treatment,
    sample_type=sample_type,
)
st.plotly_chart(figure, width="stretch")

st.subheader(f"Statistical Conclusions after {time_from_treatment_start} days")
st.caption(population_filter_description)
conclusions = statistical_conclusions(
    time_from_treatment_start=time_from_treatment_start,
    condition=condition,
    treatment=treatment,
    sample_type=sample_type,
)
st.text(conclusions)

subset_results = query_subset_analysis(
    database_path=SUBSET_DATABASE_PATH,
    condition=subpopulation_condition,
    treatment=subpopulation_treatment,
    time_from_treatment_start=int(subpopulation_timepoint),
    sample_type=subpopulation_sample_type,
)
st.subheader("Subpopulation Data View")
st.caption(
    f"{subpopulation_sample_type} samples from {subpopulation_condition} "
    f"patients treated with {subpopulation_treatment} at "
    f"{subpopulation_timepoint} days from treatment start"
)
st.dataframe(
    subset_results["subset_data"],
    height=300,
    width="stretch",
    hide_index=True,
)

project_column, response_column, sex_column = st.columns(3)
bar_red = px.colors.qualitative.Plotly[1]
project_figure = px.bar(
    subset_results["samples_per_project"],
    x="project",
    y="sample_count",
    text="sample_count",
    title="Sample Count by Project",
    labels={"project": "Project", "sample_count": "Samples"},
)
project_figure.update_traces(
    marker_color=bar_red,
    textposition="outside",
    textfont_color="#808080",
    cliponaxis=False,
)
project_figure.update_layout(xaxis_title=None)
project_column.plotly_chart(
    project_figure,
    width="stretch",
)

response_data = subset_results["subjects_per_response"].copy()
response_data["response"] = (
    response_data["response"]
    .map({"yes": "Responder", "no": "Non-responder"})
    .fillna("Unknown")
)
response_figure = px.bar(
    response_data,
    x="response",
    y="subject_count",
    text="subject_count",
    title="Subject Count by Response",
    labels={"response": "Response", "subject_count": "Subjects"},
)
response_figure.update_traces(
    marker_color=bar_red,
    textposition="outside",
    textfont_color="#808080",
    cliponaxis=False,
)
response_figure.update_layout(xaxis_title=None)
response_column.plotly_chart(
    response_figure,
    width="stretch",
)

sex_data = subset_results["subjects_per_sex"].copy()
sex_data["sex"] = (
    sex_data["sex"]
    .map({"F": "Female", "M": "Male"})
    .fillna("Unknown")
)
sex_figure = px.bar(
    sex_data,
    x="sex",
    y="subject_count",
    text="subject_count",
    title="Subject Count by Sex",
    labels={"sex": "Sex", "subject_count": "Subjects"},
)
sex_figure.update_traces(
    marker_color=bar_red,
    textposition="outside",
    textfont_color="#808080",
    cliponaxis=False,
)
sex_figure.update_layout(xaxis_title=None)
sex_column.plotly_chart(
    sex_figure,
    width="stretch",
)

