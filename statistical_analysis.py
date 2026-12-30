"""Filter cytometry results, plot population frequencies, and test CLR effects."""

import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
from statsmodels.stats.multitest import multipletests
from initial_analysis import get_relative_frequency_summary


DATABASE_PATH = Path(__file__).resolve().with_name("cytometry-data.db")
TIMEPOINTS = ("0", "7", "14")
STATISTICAL_RESULT_COLUMNS = (
    "Population",
    "CLR effect (log-ratio units)",
    "Direction",
    "Significance",
    "Raw p-value",
)


def _clr_welch_tests(counts, responder):
    """Compare each population's CLR values using two-sided Welch tests."""
    log_counts = np.log(counts)
    clr_values = log_counts - log_counts.mean(axis=1, keepdims=True)
    effects = np.empty(counts.shape[1])
    p_values = np.empty(counts.shape[1])

    for population_index in range(counts.shape[1]):
        responder_values = clr_values[responder == 1, population_index]
        non_responder_values = clr_values[responder == 0, population_index]
        effects[population_index] = (
            responder_values.mean() - non_responder_values.mean()
        )
        p_values[population_index] = stats.ttest_ind(
            responder_values,
            non_responder_values,
            alternative="two-sided",
            equal_var=False,
        ).pvalue

    return effects, p_values


def augmented_relative_frequency_summary(
    time_from_treatment_start: str,
    condition: str,
    treatment: str,
    sample_type: str,
    database_path: str,
    ):
    """Return relative frequencies filtered by metadata and treatment time."""
    if time_from_treatment_start not in TIMEPOINTS:
        raise ValueError(
            "time_from_treatment_start must be one of '0', '7', or '14'"
        )

    relative_frequencies = get_relative_frequency_summary(database_path)

    with closing(sqlite3.connect(str(database_path))) as connection:
        sample_metadata = pd.read_sql_query(
            """
            SELECT patient."Sample" AS sample,
                   patient."Subject" AS subject,
                   treatment."Condition" AS condition,
                   treatment."Treatment" AS treatment,
                   treatment."Response" AS response,
                   result."Sample_type" AS sample_type,
                   result."time_from_treatment_start" AS time_from_treatment_start
            FROM "Patient_info" AS patient
            LEFT JOIN "Treatment_info" AS treatment
                ON patient."Subject" = treatment."Subject"
            LEFT JOIN "Sample_results" AS result
                ON patient."Sample" = result."Sample"
            """,
            connection,
        )

    merged = relative_frequencies.merge(
        sample_metadata,
        on="sample",
        how="left",
        validate="many_to_one",
    )

    matches = pd.Series(True, index=merged.index)
    for column, value in (
        ("condition", condition),
        ("treatment", treatment),
        ("sample_type", sample_type),
    ):
        if value is not None:
            matches &= merged[column] == value
    matches &= (
        merged["time_from_treatment_start"]
        == int(time_from_treatment_start)
    )
    return merged.loc[matches].reset_index(drop=True)


def plot_response_frequency_by_time(
    time_from_treatment_start="14",
    condition="melanoma",
    treatment="miraclib",
    sample_type="PBMC",
    database_path=DATABASE_PATH,
):
    """Plot response and population percentages for one treatment timepoint.

    The condition, treatment, sample type, timepoint, and database arguments
    are passed through to ``augmented_relative_frequency_summary``.
    """
    data = augmented_relative_frequency_summary(
        time_from_treatment_start=time_from_treatment_start,
        condition=condition,
        treatment=treatment,
        sample_type=sample_type,
        database_path=database_path,
    )
    required = {"response", "population", "percentage"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Summary is missing required columns: {sorted(missing)}")

    data = data.copy()
    data["percentage"] = pd.to_numeric(data["percentage"], errors="coerce")
    data = data.dropna(subset=["response", "percentage"])

    populations = data["population"].drop_duplicates().tolist()
    responses = sorted(data["response"].unique(), key=str)
    response_colors = {
        response: px.colors.qualitative.Plotly[
            index % len(px.colors.qualitative.Plotly)
        ]
        for index, response in enumerate(responses)
    }

    figure = go.Figure()
    for population in populations:
        for response in responses:
            group = data.loc[
                (data["population"] == population)
                & (data["response"] == response)
            ]
            if group.empty:
                continue
            legend_name = {
                "no": "Non-Responder",
                "yes": "Responder",
            }.get(str(response).lower(), str(response))
            figure.add_trace(
                go.Box(
                    x=[population] * len(group),
                    y=group["percentage"],
                    name=legend_name,
                    legendgroup=legend_name,
                    offsetgroup=legend_name,
                    marker_color=response_colors[response],
                    showlegend=population == populations[0],
                    boxpoints=False,
                )
            )

    if data.empty:
        figure.add_annotation(
            text="No data",
            showarrow=False,
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
        )

    figure.update_layout(
        boxmode="group",
        margin={"t": 48},
        xaxis={
            "title": "Population",
            "categoryorder": "array",
            "categoryarray": populations,
        },
        yaxis_title="Frequency (%)",
        template="plotly_white",
    )
    return figure


def statistical_conclusions(
    time_from_treatment_start="14",
    condition="melanoma",
    treatment="miraclib",
    sample_type="PBMC",
    database_path=DATABASE_PATH,
    correction_method="fdr_bh",
):
    """Return a summary and a table of CLR-based responder comparisons."""
    correction_names = {
        "fdr_bh": "Benjamini–Hochberg FDR",
        "bonferroni": "Bonferroni",
    }
    if correction_method not in correction_names:
        raise ValueError(
            "correction_method must be 'fdr_bh' or 'bonferroni'"
        )

    data = augmented_relative_frequency_summary(
        time_from_treatment_start=time_from_treatment_start,
        condition=condition,
        treatment=treatment,
        sample_type=sample_type,
        database_path=database_path,
    )
    required = {"sample", "response", "population", "count"}
    missing = required.difference(data.columns)
    if missing:
        raise ValueError(f"Summary is missing required columns: {sorted(missing)}")

    data = data.copy()
    data["count"] = pd.to_numeric(data["count"], errors="coerce")
    data = data.dropna(
        subset=["sample", "response", "population", "count"]
    )
    data = data.loc[data["response"].isin(("yes", "no"))]
    if data.empty:
        return (
            "No populations had data for both responders and non-responders.",
            pd.DataFrame(columns=STATISTICAL_RESULT_COLUMNS),
        )

    responses_per_sample = data.groupby("sample")["response"].nunique()
    if (responses_per_sample > 1).any():
        raise ValueError("Each sample must have exactly one response value")

    populations = data["population"].drop_duplicates().tolist()
    if len(populations) < 2:
        raise ValueError("CLR transformation requires at least two populations")
    counts = data.pivot(
        index="sample",
        columns="population",
        values="count",
    ).reindex(columns=populations)
    if counts.isna().any().any():
        raise ValueError(
            "Every sample must have a count for each cell population"
        )
    zero_counts = counts.to_numpy() <= 0
    if zero_counts.any():
        sample_index, population_index = np.argwhere(zero_counts)[0]
        raise ValueError(
            "CLR transformation requires positive counts; "
            f"sample {counts.index[sample_index]!r} has a non-positive "
            f"count for {populations[population_index]!r}"
        )

    sample_responses = data.drop_duplicates("sample").set_index("sample")[
        "response"
    ].reindex(counts.index)
    if sample_responses.nunique() < 2:
        return (
            "No populations had data for both responders and non-responders.",
            pd.DataFrame(columns=STATISTICAL_RESULT_COLUMNS),
        )
    responder = (sample_responses == "yes").to_numpy(dtype=float)
    if (responder == 1).sum() < 2 or (responder == 0).sum() < 2:
        raise ValueError(
            "Welch's t-test requires at least two samples in each response group"
        )
    count_values = counts.to_numpy(dtype=float)
    response_effects, p_values = _clr_welch_tests(
        count_values,
        responder,
    )
    if not np.isfinite(p_values).all():
        raise RuntimeError("Welch's t-test produced non-finite p-values")
    adjusted_p_values = multipletests(
        p_values,
        method=correction_method,
    )[1]
    correction_name = correction_names[correction_method]
    summary_lines = [
        "Centered Log-Ratio (CLR) transformation with Welch's t-tests"
    ]
    significant = [
        population
        for population, adjusted_p_value in zip(
            populations, adjusted_p_values
        )
        if adjusted_p_value < 0.05
    ]
    if significant:
        summary_lines.append(
            "Significant populations (adjusted p < 0.05): "
            + ", ".join(map(str, significant))
            + "."
        )
    else:
        summary_lines.append(
            f"No population changes were significant after {correction_name} "
            "correction (adjusted p < 0.05)."
        )

    result_rows = []
    for index, (population, p_value, adjusted_p_value) in enumerate(
        zip(populations, p_values, adjusted_p_values)
    ):
        effect = response_effects[index]
        if effect > 0:
            direction = "higher"
        elif effect < 0:
            direction = "lower"
        else:
            direction = "equal"
        is_significant = adjusted_p_value < 0.05
        status = "significant" if is_significant else "not significant"
        result_rows.append(
            {
                "Population": population,
                "CLR effect (log-ratio units)": effect,
                "Direction": direction,
                "Significance": status,
                "Raw p-value": p_value,
            }
        )
    return (
        "\n".join(summary_lines),
        pd.DataFrame(result_rows, columns=STATISTICAL_RESULT_COLUMNS),
    )


if __name__ == "__main__":
    print(
        augmented_relative_frequency_summary(
            "14", "melanoma", "miraclib", "PBMC", DATABASE_PATH
        ).head(10)
    )
    plot_response_frequency_by_time().show()
    summary, population_results = statistical_conclusions(
        correction_method="fdr_bh"
    )
    print(summary)
    print(population_results.to_string(index=False))