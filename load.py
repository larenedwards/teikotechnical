"""Create the database schema and load records from cell-count.csv."""

import csv
import sqlite3
from contextlib import closing
from pathlib import Path


CSV_COLUMNS = (
    "project",
    "subject",
    "condition",
    "age",
    "sex",
    "treatment",
    "response",
    "sample",
    "sample_type",
    "time_from_treatment_start",
    "b_cell",
    "cd8_t_cell",
    "cd4_t_cell",
    "nk_cell",
    "monocyte",
)

#split into four tables to help small queries and avoid duplication of treatment info for each sample.
CREATE_TABLES = (
    """ CREATE TABLE IF NOT EXISTS Sample_results (
        Sample TEXT PRIMARY KEY,
        Sample_type TEXT NOT NULL,
        Time_from_treatment_start INTEGER NOT NULL,
        B_cell INTEGER NOT NULL CHECK (B_cell >= 0),
        Cd8_t_cell INTEGER NOT NULL CHECK (Cd8_t_cell >= 0),
        Cd4_t_cell INTEGER NOT NULL CHECK (Cd4_t_cell >= 0),
        Nk_cell INTEGER NOT NULL CHECK (Nk_cell >= 0),
        Monocyte INTEGER NOT NULL CHECK (Monocyte >= 0)
    )
    """,
    """ CREATE TABLE IF NOT EXISTS Project_info (
        Sample TEXT PRIMARY KEY
            REFERENCES Sample_results(Sample) ON DELETE CASCADE,
        Project TEXT NOT NULL
    )
    """,
    """ CREATE TABLE IF NOT EXISTS Treatment_info (
        Subject TEXT PRIMARY KEY,
        Condition TEXT NOT NULL,
        Treatment TEXT NOT NULL,
        Response TEXT CHECK (Response IN ('yes', 'no') OR Response IS NULL)
    )
    """,
    """ CREATE TABLE IF NOT EXISTS Patient_info (
        Sample TEXT PRIMARY KEY
            REFERENCES Sample_results(Sample) ON DELETE CASCADE,
        Subject TEXT NOT NULL
            REFERENCES Treatment_info(Subject),
        Age INTEGER NOT NULL CHECK (Age >= 0),
        Sex TEXT NOT NULL CHECK (Sex IN ('F', 'M'))
    )
    """,
)

INSERT_SAMPLE = """
INSERT INTO Sample_results (
    Sample, Sample_type, Time_from_treatment_start, B_cell, Cd8_t_cell,
    Cd4_t_cell, Nk_cell, Monocyte
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

INSERT_PROJECT = "INSERT INTO Project_info (Sample, Project) VALUES (?, ?)"
INSERT_PATIENT = (
    "INSERT INTO Patient_info (Sample, Subject, Age, Sex) VALUES (?, ?, ?, ?)"
)
INSERT_TREATMENT = """
INSERT INTO Treatment_info (Subject, Condition, Treatment, Response)
VALUES (?, ?, ?, ?)
"""

#loading data into .db file
def load_data():
    directory = Path(__file__).resolve().parent
    csv_path = directory / "cell-count.csv"
    database_path = directory / "cytometry-data.db"

    sample_rows = []
    project_rows = []
    patient_rows = []
    treatment_rows = {} #set - don't need duplicates.
    with csv_path.open(newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file) #reader for cvs file
        if tuple(reader.fieldnames or ()) != CSV_COLUMNS:
            raise ValueError(
                f"Unexpected CSV columns in {csv_path}: {reader.fieldnames}"
            )

        for line_number, row in enumerate(reader, start=2): #parsing csv and uploading to database
            if None in row or any(row[column] is None for column in CSV_COLUMNS):
                raise ValueError(f"Malformed CSV row at line {line_number}")

            try:
                sample = row["sample"]
                subject = row["subject"]
                treatment_record = (
                    row["condition"],
                    row["treatment"],
                    row["response"] or None,
                )
                sample_rows.append(
                    (
                        sample,
                        row["sample_type"],
                        int(row["time_from_treatment_start"]),
                        int(row["b_cell"]),
                        int(row["cd8_t_cell"]),
                        int(row["cd4_t_cell"]),
                        int(row["nk_cell"]),
                        int(row["monocyte"]),
                    )
                )
                project_rows.append((sample, row["project"]))
                patient_rows.append(
                    (sample, subject, int(row["age"]), row["sex"])
                )
            except ValueError as error:
                raise ValueError(
                    f"Invalid value in CSV row at line {line_number}"
                ) from error
            if (
                subject in treatment_rows
                and treatment_rows[subject] != treatment_record
            ):
                raise ValueError(
                    f"Inconsistent treatment data for subject {subject!r} "
                    f"at CSV line {line_number}"
                )
            treatment_rows[subject] = treatment_record

    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            connection.execute("BEGIN")
            connection.execute("DROP TABLE IF EXISTS cell_counts")
            for create_table in CREATE_TABLES:
                connection.execute(create_table)

            connection.execute("DELETE FROM Project_info")
            connection.execute("DELETE FROM Patient_info")
            connection.execute("DELETE FROM Sample_results")
            connection.execute("DELETE FROM Treatment_info")

            connection.executemany(
                INSERT_TREATMENT,
                (
                    (subject, *treatment)
                    for subject, treatment in treatment_rows.items()
                ),
            )
            connection.executemany(INSERT_SAMPLE, sample_rows)
            connection.executemany(INSERT_PROJECT, project_rows)
            connection.executemany(INSERT_PATIENT, patient_rows)

    print(
        f"Loaded {len(sample_rows)} samples and {len(treatment_rows)} subjects "
        f"into {database_path}"
    )


if __name__ == "__main__":
    load_data()