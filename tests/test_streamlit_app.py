"""Test dashboard filters, rendered data, and chart formatting."""

import json
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from subset_analysis import DATABASE_PATH, query_subset_analysis


class StreamlitDashboardTests(unittest.TestCase):
    def test_tabs_show_only_their_filters_and_content(self):
        app_path = Path(__file__).resolve().parents[1] / "streamlit_app.py"
        app = AppTest.from_file(str(app_path)).run(timeout=60)

        self.assertFalse(app.exception, [error.message for error in app.exception])
        self.assertEqual(
            [tab.label for tab in app.tabs],
            ["Population Frequency", "Subpopulation Analysis"],
        )
        self.assertIn(
            "Loblaw Bio Cytometry Dashboard",
            [element.value for element in app.title],
        )
        self.assertIn(
            "Laren Edwards Teiknical Interview",
            [element.value for element in app.subheader],
        )
        self.assertEqual(
            [(widget.label, widget.options, widget.value) for widget in app.selectbox],
            [
                ("Time from treatment start", ["14", "7", "0"], "14"),
                ("Condition", ["melanoma", "carcinoma"], "melanoma"),
                ("Treatment", ["miraclib", "phauximab"], "miraclib"),
                ("Sample type", ["PBMC", "WB"], "PBMC"),
                (
                    "Correction method",
                    ["Benjamini–Hochberg FDR", "Bonferroni"],
                    "Benjamini–Hochberg FDR",
                ),
            ],
        )
        self.assertEqual(
            app.dataframe[0].value.columns.tolist(),
            ["sample", "total_count", "population", "count", "percentage"],
        )
        self.assertEqual(
            app.dataframe[1].value.columns.tolist(),
            [
                "Population",
                "CLR effect (log-ratio units)",
                "Direction",
                "Significance",
                "Raw p-value",
            ],
        )
        self.assertEqual(len(app.dataframe[1].value), 5)
        self.assertIn("Significance", app.dataframe[1].value.columns)
        captions = [element.value for element in app.caption]
        self.assertIn(
            "All samples and their relative frequencies across the five cell populations",
            captions,
        )
        self.assertIn(
            "PBMC samples from melanoma patients treated with miraclib",
            captions,
        )
        self.assertEqual(
            captions.count(
                "PBMC samples from melanoma patients treated with miraclib"
            ),
            1,
        )
        charts = app.get("plotly_chart")
        self.assertEqual(len(charts), 1)
        statistical_plot_spec = json.loads(charts[0].proto.spec)
        responder_red = next(
            trace["marker"]["color"]
            for trace in statistical_plot_spec["data"]
            if trace["name"] == "Responder"
        )
        self.assertEqual(
            len(
                next(
                    element.value
                    for element in app.text
                    if "Centered Log-Ratio (CLR)" in element.value
                ).splitlines()
            ),
            2,
        )
        self.assertEqual(len(app.dataframe[1].value), 5)
        self.assertIn("Significance", app.dataframe[1].value.columns)

        app.selectbox[4].select("Bonferroni").run()
        self.assertTrue(
            any("Bonferroni correction" in element.value for element in app.text)
        )
        summary_text = next(
            element.value
            for element in app.text
            if "Centered Log-Ratio (CLR)" in element.value
        )
        self.assertEqual(len(summary_text.splitlines()), 2)

        app.selectbox[0].select("7").run()
        self.assertFalse(app.exception, [error.message for error in app.exception])
        summary_text = next(
            element.value
            for element in app.text
            if "Centered Log-Ratio (CLR)" in element.value
        )
        self.assertEqual(
            len(summary_text.splitlines()),
            1,
        )
        self.assertNotIn("Significance", app.dataframe[1].value.columns)

        app.session_state["dashboard_sheet"] = "Subpopulation Analysis"
        app.run(timeout=60)
        self.assertFalse(app.exception, [error.message for error in app.exception])
        self.assertIn(
            "Loblaw Bio Cytometry Dashboard",
            [element.value for element in app.title],
        )
        self.assertIn(
            "Laren Edwards Teiknical Interview",
            [element.value for element in app.subheader],
        )
        self.assertEqual(
            [(widget.label, widget.options, widget.value) for widget in app.selectbox],
            [
                ("Time from treatment start", ["0", "7", "14"], "0"),
                ("Condition", ["melanoma", "carcinoma", "healthy"], "melanoma"),
                ("Treatment", ["miraclib", "phauximab", "none"], "miraclib"),
                ("Sample type", ["PBMC", "WB"], "PBMC"),
            ],
        )
        self.assertEqual(
            app.dataframe[0].value.columns.tolist(),
            ["sample", "project", "subject", "treatment", "sex", "response"],
        )
        self.assertEqual(len(app.get("plotly_chart")), 3)
        for chart in app.get("plotly_chart"):
            chart_spec = json.loads(chart.proto.spec)
            bar_trace = chart_spec["data"][0]
            self.assertEqual(bar_trace["marker"]["color"], responder_red)
            self.assertEqual(bar_trace["textposition"], "outside")
            self.assertEqual(bar_trace["textfont"]["color"], "#808080")
            self.assertIn("text", bar_trace)
            self.assertFalse(
                chart_spec["layout"]["xaxis"].get("title", {}).get("text")
            )

        app.selectbox[0].select("7").run()
        self.assertFalse(app.exception, [error.message for error in app.exception])
        expected_subset = query_subset_analysis(
            DATABASE_PATH,
            condition="melanoma",
            treatment="miraclib",
            time_from_treatment_start=7,
            sample_type="PBMC",
        )["subset_data"]
        self.assertEqual(
            set(app.dataframe[0].value["sample"]),
            set(expected_subset["sample"]),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
