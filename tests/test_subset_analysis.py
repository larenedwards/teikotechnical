"""Test the filtered subset query and its metadata joins."""

from contextlib import closing
import sqlite3
import unittest

import pandas as pd

from subset_analysis import DATABASE_PATH, query_subset_analysis


class SubsetAnalysisTests(unittest.TestCase):
    def test_joins_and_filters_using_database_schema(self):
        results = query_subset_analysis(
            DATABASE_PATH,
            condition="melanoma",
            treatment="miraclib",
            time_from_treatment_start=0,
            sample_type="PBMC",
        )

        with closing(sqlite3.connect(str(DATABASE_PATH))) as connection:
            expected_samples = {
                row[0]
                for row in connection.execute(
                    """
                    SELECT sample.Sample
                    FROM Sample_results AS sample
                    JOIN Patient_info AS patient
                        ON patient.Sample = sample.Sample
                    JOIN Treatment_info AS treatment
                        ON treatment.Subject = patient.Subject
                    WHERE treatment.Condition = ?
                      AND treatment.Treatment = ?
                      AND sample.Time_from_treatment_start = ?
                      AND sample.Sample_type = ?
                    """,
                    ("melanoma", "miraclib", 0, "PBMC"),
                )
            }

        subset_data = results["subset_data"]
        self.assertIsInstance(subset_data, pd.DataFrame)
        self.assertFalse(subset_data.empty)
        self.assertEqual(set(subset_data["sample"]), expected_samples)
        self.assertTrue((subset_data["treatment"] == "miraclib").all())
        self.assertEqual(
            set(subset_data.columns),
            {"sample", "project", "subject", "treatment", "sex", "response"},
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
