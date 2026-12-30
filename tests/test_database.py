"""Test database table summaries and patient-anchored left joins."""

import sqlite3
import unittest
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().parents[1] / "cytometry-data.db"

LEFT_JOIN_EXAMPLES = (
    (
        "Patient_info + Treatment_info",
        """
        SELECT patient.Sample, patient.Subject, patient.Age, patient.Sex,
               treatment.Condition, treatment.Treatment, treatment.Response
        FROM Patient_info AS patient
        LEFT JOIN Treatment_info AS treatment
            ON patient.Subject = treatment.Subject
        """,
    ),
    (
        "Patient_info + Project_info",
        """
        SELECT patient.Sample, patient.Subject, patient.Age, patient.Sex,
               project.Project
        FROM Patient_info AS patient
        LEFT JOIN Project_info AS project
            ON patient.Sample = project.Sample
        """,
    ),
    (
        "Patient_info + Sample_results",
        """
        SELECT patient.Sample, patient.Subject, patient.Age, patient.Sex,
               result.Sample_type, result.Time_from_treatment_start,
               result.B_cell, result.Cd8_t_cell, result.Cd4_t_cell,
               result.Nk_cell, result.Monocyte
        FROM Patient_info AS patient
        LEFT JOIN Sample_results AS result
            ON patient.Sample = result.Sample
        """,
    ),
)


def quote_identifier(identifier):
    return '"' + identifier.replace('"', '""') + '"'


class CytometryDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DATABASE_PATH.is_file():
            raise FileNotFoundError(f"Database not found: {DATABASE_PATH}")
        cls.connection = sqlite3.connect(str(DATABASE_PATH))

    @classmethod
    def tearDownClass(cls):
        cls.connection.close()

    def test_display_counts_types_and_first_five_rows_for_each_table(self):
        tables = [
            row[0]
            for row in self.connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """
            )
        ]
        self.assertTrue(tables, "The database should contain user tables")

        print("\nDatabase table summaries:")
        for table in tables:
            quoted_table = quote_identifier(table)
            columns = self.connection.execute(
                f"PRAGMA table_info({quoted_table})"
            ).fetchall()
            count = self.connection.execute(
                f"SELECT COUNT(*) FROM {quoted_table}"
            ).fetchone()[0]
            rows = self.connection.execute(
                f"SELECT * FROM {quoted_table} LIMIT 5"
            ).fetchall()
            column_types = [(column[1], column[2]) for column in columns]

            with self.subTest(table=table):
                self.assertTrue(columns, "Each table should have columns")
                self.assertEqual(len(rows), min(5, count))

            print(f"\n{table}: {count} rows")
            print(f"Declared column types: {column_types}")
            print(f"First {len(rows)} rows: {rows}")

    def test_display_three_left_joins_anchored_on_patient_info(self):
        patient_count = self.connection.execute(
            "SELECT COUNT(*) FROM Patient_info"
        ).fetchone()[0]

        for label, query in LEFT_JOIN_EXAMPLES:
            with self.subTest(example=label):
                rows = self.connection.execute(query + " LIMIT 5").fetchall()
                columns = [
                    description[0]
                    for description in self.connection.execute(
                        query + " LIMIT 0"
                    ).description
                ]
                joined_count = self.connection.execute(
                    f"SELECT COUNT(*) FROM ({query}) AS joined"
                ).fetchone()[0]

                self.assertEqual(
                    joined_count,
                    patient_count,
                    "Each left join should preserve one row per patient sample",
                )

                print(f"\n{label} (left join onto Patient_info)")
                print(f"Columns: {columns}")
                print(f"First {len(rows)} rows: {rows}")
                print(f"Joined rows: {joined_count}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
