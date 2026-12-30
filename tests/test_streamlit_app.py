"""Test dashboard filters, rendered data, and chart formatting."""

import json
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from subset_analysis import DATABASE_PATH, query_subset_analysis


class StreamlitDashboardTests(unittest.TestCase):
    def test_displays_filter_options_summary_and_plot(self):
        app_path = Path(__file__).resolve().parents[1] / "streamlit_app.py"
        app = AppTest.from_file(str(app_path)).run(timeout=60)

        self.assertFalse(app.exception, [error.message for error in app.exception])
        self.assertEqual(
            [(widget.label, widget.options, widget.value) for widget in app.selectbox],
            [
                ("Time from treatment start", ["14", "7", "0"], "14"),
                ("Condition", ["melanoma", "carcinoma", "healthy"], "melanoma"),
                ("Treatment", ["miraclib", "phauximab"], "miraclib"),
                ("Sample type", ["PBMC", "WB"], "PBMC"),
                ("Time from treatment start", ["0", "7", "14"], "0"),
                ("Condition", ["melanoma", "carcinoma", "healthy"], "melanoma"),
                ("Treatment", ["miraclib", "phauximab"], "miraclib"),
                ("Sample type", ["PBMC", "WB"], "PBMC"),
            ],
        )
        self.assertEqual(
            app.dataframe[0].value.columns.tolist(),
            ["sample", "total_count", "population", "count", "percentage"],
        )
        self.assertEqual(
            app.dataframe[1].value.columns.tolist(),
            ["sample", "project", "subject", "treatment", "sex", "response"],
        )
        self.assertFalse(app.dataframe[1].value.empty)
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
            2,
        )
        self.assertIn(
            "PBMC samples from melanoma patients treated with miraclib at "
            "0 days from treatment start",
            captions,
        )
        charts = app.get("plotly_chart")
        self.assertEqual(len(charts), 4)
        statistical_plot_spec = json.loads(charts[0].proto.spec)
        responder_red = next(
            trace["marker"]["color"]
            for trace in statistical_plot_spec["data"]
            if trace["name"] == "yes"
        )
        for chart in charts[1:]:
            chart_spec = json.loads(chart.proto.spec)
            bar_trace = chart_spec["data"][0]
            self.assertEqual(
                bar_trace["marker"]["color"],
                responder_red,
            )
            self.assertEqual(bar_trace["textposition"], "outside")
            self.assertEqual(bar_trace["textfont"]["color"], "#808080")
            self.assertIn("text", bar_trace)
            self.assertFalse(
                chart_spec["layout"]["xaxis"].get("title", {}).get("text")
            )
        self.assertTrue(
            any("CLR" in element.value for element in app.text)
        )

        app.selectbox[4].select("7").run()
        self.assertFalse(app.exception, [error.message for error in app.exception])
        expected_subset = query_subset_analysis(
            DATABASE_PATH,
            condition="melanoma",
            treatment="miraclib",
            time_from_treatment_start=7,
            sample_type="PBMC",
        )["subset_data"]
        self.assertEqual(
            set(app.dataframe[1].value["sample"]),
            set(expected_subset["sample"]),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
