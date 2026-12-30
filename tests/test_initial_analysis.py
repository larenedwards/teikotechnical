"""Test relative-frequency summaries derived from Sample_results."""

import sqlite3
import unittest
from unittest.mock import patch

import pandas as pd

from initial_analysis import (
    DATABASE_PATH,
    SUMMARY_COLUMNS,
    display_relative_frequency_summary,
    get_relative_frequency_summary,
)


class RelativeFrequencySummaryTests(unittest.TestCase):
    def test_calculates_five_population_rows_per_sample_from_sample_results(self):
        with sqlite3.connect(str(DATABASE_PATH)) as connection:
            sample_count = connection.execute(
                'SELECT COUNT(*) FROM "Sample_results"'
            ).fetchone()[0]
            first_sample = connection.execute(
                """
                SELECT "Sample", "B_cell", "Cd8_t_cell", "Cd4_t_cell",
                       "Nk_cell", "Monocyte"
                FROM "Sample_results"
                ORDER BY "Sample"
                LIMIT 1
                """
            ).fetchone()
            first_two_sample_ids = [
                row[0]
                for row in connection.execute(
                    'SELECT "Sample" FROM "Sample_results" '
                    'ORDER BY "Sample" LIMIT 2'
                )
            ]

        summary = get_relative_frequency_summary()
        self.assertIsInstance(summary, pd.DataFrame)
        self.assertEqual(len(summary), sample_count * 5)
        self.assertEqual(tuple(summary.columns), SUMMARY_COLUMNS)
        self.assertEqual(
            summary["sample"].iloc[:10].tolist(),
            [first_two_sample_ids[0]] * 5 + [first_two_sample_ids[1]] * 5,
        )

        sample_id, *counts = first_sample
        total_count = sum(counts)
        first_sample_rows = summary.loc[summary["sample"] == sample_id]
        self.assertEqual(len(first_sample_rows), 5)
        self.assertEqual(
            first_sample_rows["population"].tolist(),
            ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"],
        )
        self.assertEqual(
            first_sample_rows["count"].tolist(),
            counts,
        )
        self.assertTrue(
            (first_sample_rows["total_count"] == total_count).all()
        )
        self.assertAlmostEqual(
            first_sample_rows["percentage"].sum(),
            100.0,
        )

    def test_display_function_returns_dataframe_for_rendering(self):
        summary = pd.DataFrame(
            [
                {
                    "sample": "sample001",
                    "total_count": 100,
                    "population": "b_cell",
                    "count": 25,
                    "percentage": 25.0,
                }
            ],
            columns=SUMMARY_COLUMNS,
        )
        with patch(
            "initial_analysis.get_relative_frequency_summary",
            return_value=summary,
        ):
            result = display_relative_frequency_summary()

        self.assertIs(result, summary)


if __name__ == "__main__":
    unittest.main(verbosity=2)
