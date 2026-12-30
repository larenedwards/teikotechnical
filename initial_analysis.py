"""Build per-sample immune-cell counts and relative-frequency summaries."""

import sqlite3
from contextlib import closing
from pathlib import Path
import pandas as pd


DATABASE_PATH = Path(__file__).resolve().with_name("cytometry-data.db")
POPULATIONS = (
    ("b_cell", "B_cell"),
    ("cd8_t_cell", "Cd8_t_cell"),
    ("cd4_t_cell", "Cd4_t_cell"),
    ("nk_cell", "Nk_cell"),
    ("monocyte", "Monocyte"),
)
SUMMARY_COLUMNS = ("sample", "total_count", "population", "count", "percentage")


def get_relative_frequency_summary(database_path=DATABASE_PATH):
    """Return one relative-frequency row per sample and cell population."""
    population_query_columns = ", ".join(
        f'"{database_column}"' for _, database_column in POPULATIONS
    )
    query = (
        f'SELECT "Sample", {population_query_columns} '
        'FROM "Sample_results" ORDER BY "Sample"'
    )
    with closing(sqlite3.connect(str(database_path))) as connection:
        sample_counts = pd.read_sql_query(query, connection)

    if sample_counts.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)

    database_population_columns = [
        database_column for _, database_column in POPULATIONS
    ]
    sample_counts = sample_counts.rename(columns={"Sample": "sample"})
    sample_counts["total_count"] = sample_counts[
        database_population_columns
    ].sum(axis=1)
    zero_count_samples = sample_counts.loc[
        sample_counts["total_count"] == 0, "sample"
    ]
    if not zero_count_samples.empty:
        sample = zero_count_samples.iloc[0]
        raise ValueError(
            f"Cannot calculate relative frequencies for sample {sample!r}: "
            "its total cell count is zero"
        )

    summary = sample_counts.melt(
        id_vars=("sample", "total_count"),
        value_vars=database_population_columns,
        var_name="population",
        value_name="count",
    )
    population_names = {
        database_column: population
        for population, database_column in POPULATIONS
    }
    summary["population"] = summary["population"].map(population_names)
    summary["percentage"] = (
        summary["count"] / summary["total_count"] * 100
    )
    population_order = {
        population: index
        for index, (population, _) in enumerate(POPULATIONS)
    }
    summary["_population_order"] = summary["population"].map(population_order)
    summary = summary.sort_values(
        ["sample", "_population_order"], kind="stable"
    )
    return summary.loc[:, SUMMARY_COLUMNS].reset_index(drop=True)


def display_relative_frequency_summary(database_path=DATABASE_PATH):
    """Return the summary DataFrame for notebook or console display."""
    return get_relative_frequency_summary(database_path)


if __name__ == "__main__":
    print(display_relative_frequency_summary().head(10))