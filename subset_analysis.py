"""Query filtered sample metadata and aggregate project and subject counts."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

DATABASE_PATH = Path(__file__).resolve().with_name("cytometry-data.db")

def query_subset_analysis(
    database_path,
    condition=None,
    treatment=None,
    time_from_treatment_start=None,
    sample_type=None,
):
    """Return sample, subject, treatment, sex, and response fields.

    Joins Sample_results to Patient_info and Treatment_info using their
    sample and subject identifiers. Optional filters use exact matches.
    """
    sql = """
        SELECT
            s.Sample AS sample,
            pr.Project AS project,
            t.Subject AS subject,
            t.Treatment AS treatment,
            p.Sex AS sex,
            t.Response AS response
        FROM Sample_results AS s
        LEFT JOIN Patient_info AS p ON p.Sample = s.Sample
        LEFT JOIN Treatment_info AS t ON t.Subject = p.Subject
        LEFT JOIN Project_info AS pr ON pr.Sample = s.Sample
    """
    filters = []
    parameters = []
    for column, value in (
        ("t.Condition", condition),
        ("t.Treatment", treatment),
        ("s.Time_from_treatment_start", time_from_treatment_start),
        ("s.Sample_type", sample_type),
    ):
        if value is not None:
            filters.append(f"{column} = ?")
            parameters.append(value)

    if filters:
        sql += " WHERE " + " AND ".join(filters)

    with closing(sqlite3.connect(Path(database_path))) as connection:
        short_data = pd.read_sql_query(sql, connection, params=parameters)

    samples_per_project = (
        short_data.groupby("project", dropna=False)["sample"]
        .nunique()
        .rename("sample_count")
        .reset_index()
    )

    subjects = short_data.drop_duplicates("subject")
    subjects_per_response = (
        subjects.groupby("response", dropna=False)["subject"]
        .nunique()
        .rename("subject_count")
        .reset_index()
    )
    subjects_per_sex = (
        subjects.groupby("sex", dropna=False)["subject"]
        .nunique()
        .rename("subject_count")
        .reset_index()
    )

    return {
        "subset_data": short_data,
        "samples_per_project": samples_per_project,
        "subjects_per_response": subjects_per_response,
        "subjects_per_sex": subjects_per_sex,
    }


if __name__ == "__main__":
    print(
        query_subset_analysis(
            DATABASE_PATH,
            condition="melanoma",
            treatment="miraclib",
            time_from_treatment_start=0,
            sample_type="PBMC",
        )
    )