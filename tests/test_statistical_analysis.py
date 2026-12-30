"""Test filtered frequency plots and CLR-based responder statistics."""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from statistical_analysis import (
    DATABASE_PATH,
    _clr_welch_tests,
    augmented_relative_frequency_summary,
    plot_response_frequency_by_time,
    statistical_conclusions,
)


class FilteredRelativeFrequencyTests(unittest.TestCase):
    def test_clr_welch_tests_identify_population_effects(self):
        rng = np.random.default_rng(17)
        non_responder_alpha = np.array([40.0, 20.0, 15.0, 15.0, 10.0])
        responder_alpha = np.array([20.0, 40.0, 15.0, 15.0, 10.0])
        compositions = np.vstack(
            (
                rng.dirichlet(non_responder_alpha, size=300),
                rng.dirichlet(responder_alpha, size=300),
            )
        )
        responder = np.r_[np.zeros(300), np.ones(300)]

        effects, p_values = _clr_welch_tests(
            compositions, responder
        )

        self.assertLess(effects[0], 0)
        self.assertGreater(effects[1], 0)
        self.assertLess(p_values[0], 0.05)
        self.assertLess(p_values[1], 0.05)

        sample_scales = np.arange(1, len(compositions) + 1)[:, None]
        scaled_effects, scaled_p_values = _clr_welch_tests(
            compositions * sample_scales,
            responder,
        )
        np.testing.assert_allclose(effects, scaled_effects)
        np.testing.assert_allclose(p_values, scaled_p_values)

    def test_filters_by_condition_treatment_and_sample_type(self):
        summary = augmented_relative_frequency_summary(
            "0", "melanoma", "miraclib", "PBMC", DATABASE_PATH
        )

        self.assertFalse(summary.empty)
        self.assertTrue((summary["condition"] == "melanoma").all())
        self.assertTrue((summary["treatment"] == "miraclib").all())
        self.assertTrue((summary["sample_type"] == "PBMC").all())
        self.assertTrue((summary["time_from_treatment_start"] == 0).all())
        self.assertTrue((summary.groupby("sample").size() == 5).all())

    def test_plot_uses_percentage_column(self):
        figure = plot_response_frequency_by_time("0")

        self.assertIsInstance(figure, go.Figure)
        self.assertIsNone(figure.layout.title.text)
        self.assertEqual(figure.layout.yaxis.title.text, "Frequency (%)")
        self.assertEqual(
            list(figure.layout.xaxis.categoryarray),
            ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"],
        )
        self.assertEqual(
            figure.layout.legend.title.text,
            None,
        )
        self.assertEqual(
            {trace.name for trace in figure.data},
            {"Non-Responder", "Responder"},
        )
        self.assertEqual(len(figure.data), 10)

    def test_summary_filters_by_each_allowed_timepoint(self):
        for timepoint in ("0", "7", "14"):
            with self.subTest(timepoint=timepoint):
                summary = augmented_relative_frequency_summary(
                    timepoint, "melanoma", "miraclib", "PBMC", DATABASE_PATH
                )
                self.assertFalse(summary.empty)
                self.assertTrue(
                    (
                        summary["time_from_treatment_start"]
                        == int(timepoint)
                    ).all()
                )

    def test_plot_rejects_timepoints_outside_the_allowed_strings(self):
        for timepoint in ("1", "07", 0, None):
            with self.subTest(timepoint=timepoint):
                with self.assertRaisesRegex(ValueError, "must be one of"):
                    augmented_relative_frequency_summary(
                        timepoint, "melanoma", "miraclib", "PBMC", DATABASE_PATH
                    )

    def test_plot_passes_all_arguments_to_summary_function(self):
        summary = pd.DataFrame(
            [
                {
                    "response": "yes",
                    "population": "b_cell",
                    "percentage": 25.0,
                }
            ]
        )
        with patch(
            "statistical_analysis.augmented_relative_frequency_summary",
            return_value=summary,
        ) as summary_function:
            figure = plot_response_frequency_by_time(
                "7",
                condition=None,
                treatment="miraclib",
                sample_type=None,
                database_path="cytometry-data.db",
            )

        summary_function.assert_called_once_with(
            time_from_treatment_start="7",
            condition=None,
            treatment="miraclib",
            sample_type=None,
            database_path="cytometry-data.db",
        )

    def test_statistical_conclusions_uses_response_values(self):
        conclusions, population_results = statistical_conclusions()

        self.assertIn("Centered Log-Ratio (CLR)", conclusions)
        self.assertIn("Welch's t-tests", conclusions)
        self.assertNotIn("Dirichlet regression", conclusions)
        self.assertIn("Benjamini–Hochberg FDR correction", conclusions)
        lines = conclusions.splitlines()
        significance_conclusion = next(
            line
            for line in lines
            if line.startswith("Significant populations")
            or line.startswith("No population changes")
        )
        self.assertEqual(len(lines), 2)
        self.assertEqual(len(population_results), 5)
        self.assertEqual(
            population_results.columns.tolist(),
            [
                "Population",
                "CLR effect (log-ratio units)",
                "Direction",
                "Significance",
                "Raw p-value",
            ],
        )
        self.assertIn("b_cell", population_results["Population"].tolist())
        self.assertTrue(
            population_results["Direction"].isin(
                ["higher", "lower", "equal"]
            ).all()
        )
        self.assertTrue(
            population_results["Significance"].isin(
                ["significant", "not significant"]
            ).all()
        )
        self.assertEqual(lines[1], significance_conclusion)

    def test_statistical_conclusions_rejects_zero_population_counts(self):
        populations = (
            "b_cell",
            "cd8_t_cell",
            "cd4_t_cell",
            "nk_cell",
            "monocyte",
        )
        rows = []
        for sample, response in (("sample_no", "no"), ("sample_yes", "yes")):
            for index, population in enumerate(populations):
                count = 0 if sample == "sample_no" and index == 0 else 10
                rows.append(
                    {
                        "sample": sample,
                        "response": response,
                        "population": population,
                        "count": count,
                        "percentage": count * 2,
                    }
                )

        with patch(
            "statistical_analysis.augmented_relative_frequency_summary",
            return_value=pd.DataFrame(rows),
        ):
            with self.assertRaisesRegex(ValueError, "requires positive counts"):
                statistical_conclusions()

    def test_statistical_conclusions_accepts_bonferroni(self):
        with patch(
            "statistical_analysis.multipletests",
            return_value=(None, [1.0] * 5, None, None),
        ) as correction:
            conclusions, population_results = statistical_conclusions(
                correction_method="bonferroni"
            )

        self.assertEqual(
            correction.call_args.kwargs["method"],
            "bonferroni",
        )
        self.assertIn("Bonferroni correction", conclusions)
        self.assertEqual(len(population_results), 5)

    def test_statistical_conclusions_rejects_unknown_correction(self):
        with self.assertRaisesRegex(ValueError, "correction_method"):
            statistical_conclusions(correction_method="sidak")

    def test_none_disables_only_the_corresponding_filter(self):
        with tempfile.TemporaryDirectory() as temp_directory:
            database_path = Path(temp_directory) / "filters.db"
            connection = sqlite3.connect(str(database_path))
            try:
                connection.executescript(
                    """
                    CREATE TABLE Sample_results (
                        Sample TEXT PRIMARY KEY,
                        Sample_type TEXT,
                        Time_from_treatment_start INTEGER,
                        B_cell INTEGER,
                        Cd8_t_cell INTEGER,
                        Cd4_t_cell INTEGER,
                        Nk_cell INTEGER,
                        Monocyte INTEGER
                    );
                    CREATE TABLE Patient_info (
                        Sample TEXT PRIMARY KEY,
                        Subject TEXT
                    );
                    CREATE TABLE Treatment_info (
                        Subject TEXT PRIMARY KEY,
                        Condition TEXT,
                        Treatment TEXT,
                        Response TEXT
                    );
                    """
                )
                samples = (
                    ("melanoma_pbmc", "PBMC", "subject1"),
                    ("carcinoma_pbmc", "PBMC", "subject2"),
                    ("melanoma_other_treatment", "PBMC", "subject3"),
                    ("melanoma_plasma", "Plasma", "subject4"),
                )
                connection.executemany(
                    """
                    INSERT INTO Sample_results (
                        Sample, Sample_type, Time_from_treatment_start,
                        B_cell, Cd8_t_cell, Cd4_t_cell, Nk_cell, Monocyte
                    ) VALUES (?, ?, 0, 10, 20, 30, 20, 20)
                    """,
                    ((sample, sample_type) for sample, sample_type, _ in samples),
                )
                connection.executemany(
                    "INSERT INTO Patient_info VALUES (?, ?)",
                    ((sample, subject) for sample, _, subject in samples),
                )
                connection.executemany(
                    "INSERT INTO Treatment_info VALUES (?, ?, ?, NULL)",
                    (
                        (subject, condition, treatment)
                        for subject, condition, treatment in (
                            ("subject1", "melanoma", "miraclib"),
                            ("subject2", "carcinoma", "miraclib"),
                            ("subject3", "melanoma", "placebo"),
                            ("subject4", "melanoma", "miraclib"),
                        )
                    ),
                )
                connection.commit()
            finally:
                connection.close()

            database_path = str(database_path)
            condition_unfiltered = augmented_relative_frequency_summary(
                "0", None, "miraclib", "PBMC", database_path
            )
            treatment_unfiltered = augmented_relative_frequency_summary(
                "0", "melanoma", None, "PBMC", database_path
            )
            sample_type_unfiltered = augmented_relative_frequency_summary(
                "0", "melanoma", "miraclib", None, database_path
            )
            all_unfiltered = augmented_relative_frequency_summary(
                "0",
                None,
                None,
                None,
                database_path,
            )

        self.assertEqual(
            set(condition_unfiltered["condition"]),
            {"melanoma", "carcinoma"},
        )
        self.assertEqual(
            set(treatment_unfiltered["treatment"]),
            {"miraclib", "placebo"},
        )
        self.assertEqual(
            set(sample_type_unfiltered["sample_type"]),
            {"PBMC", "Plasma"},
        )
        self.assertEqual(len(all_unfiltered), 4 * 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
