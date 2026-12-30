"""Rebuild the cytometry database and run dashboard analysis stages."""

from initial_analysis import get_relative_frequency_summary
from load import load_data
from statistical_analysis import (
    DATABASE_PATH,
    plot_response_frequency_by_time,
    statistical_conclusions,
)
from subset_analysis import query_subset_analysis


def run_pipeline():
    print("Stage 1: loading source data")
    load_data()

    print("\nStage 2: calculating relative frequencies")
    frequency_summary = get_relative_frequency_summary(DATABASE_PATH)
    print(f"Generated {len(frequency_summary)} sample-population rows.")
    print(frequency_summary.head().to_string(index=False))

    print("\nStage 3: response-frequency plot and statistical conclusions")
    frequency_plot = plot_response_frequency_by_time(
        database_path=DATABASE_PATH
    )
    print(f"Generated Plotly figure with {len(frequency_plot.data)} traces.")
    conclusion_summary, population_results = statistical_conclusions(
        database_path=DATABASE_PATH
    )
    print(conclusion_summary)
    print(population_results.to_string(index=False))

    print("\nStage 4: filtered subpopulation data and counts")
    subset_results = query_subset_analysis(
        DATABASE_PATH,
        condition="melanoma",
        treatment="miraclib",
        time_from_treatment_start=0,
        sample_type="PBMC",
    )
    print("Subpopulation data preview:")
    print(subset_results["subset_data"].head().to_string(index=False))
    for key in (
        "samples_per_project",
        "subjects_per_response",
        "subjects_per_sex",
    ):
        print(f"\n{key}:")
        print(subset_results[key].to_string(index=False))


if __name__ == "__main__":
    run_pipeline()
