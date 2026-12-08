import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from step_response_lab import analyze, main


class StepResponseTests(unittest.TestCase):
    def write_csv(self, contents):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "capture.csv"
        path.write_text(contents, encoding="utf-8")
        return path

    def test_rising_step_metrics_interpolate_crossings(self):
        path = self.write_csv(
            "time_s,setpoint,output\n"
            "0,0,0\n"
            "1,100,0\n"
            "1.2,100,20\n"
            "1.4,100,40\n"
            "1.6,100,60\n"
            "1.8,100,80\n"
            "2,100,100\n"
            "2.2,100,100\n"
            "2.4,100,100\n"
            "2.6,100,100\n"
        )
        metrics = analyze(path)
        self.assertAlmostEqual(metrics.rise_time_s, 0.8)
        self.assertAlmostEqual(metrics.settling_time_s, 1.0)
        self.assertAlmostEqual(metrics.overshoot_percent, 0.0)

    def test_falling_step_uses_correct_direction(self):
        path = self.write_csv(
            "time_s,setpoint,output\n"
            "0,1,10\n"
            "1,0,10\n"
            "1.2,0,7.5\n"
            "1.4,0,5\n"
            "1.6,0,2.5\n"
            "1.8,0,0\n"
            "2,0,0\n"
            "2.2,0,0\n"
            "2.4,0,0\n"
            "2.6,0,0\n"
        )
        metrics = analyze(path)
        self.assertAlmostEqual(metrics.rise_time_s, 0.64)
        self.assertAlmostEqual(metrics.settling_time_s, 0.8)
        self.assertEqual(metrics.overshoot_percent, 0.0)

    def test_overshoot_and_no_settling_are_reported(self):
        path = self.write_csv(
            "time_s,setpoint,output\n"
            "0,0,0\n1,1,0\n2,1,0.5\n3,1,1.2\n4,1,0.8\n5,1,1.2\n"
        )
        metrics = analyze(path, tail_fraction=0.4)
        self.assertGreater(metrics.overshoot_percent, 0)
        self.assertIsNone(metrics.settling_time_s)

    def test_second_setpoint_transition_is_rejected(self):
        path = self.write_csv("time_s,setpoint,output\n0,0,0\n1,1,0\n2,2,1\n")
        with self.assertRaisesRegex(ValueError, "only one setpoint transition"):
            analyze(path)

    def test_non_increasing_time_is_rejected(self):
        path = self.write_csv("time_s,setpoint,output\n0,0,0\n1,1,0\n1,1,1\n")
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            analyze(path)

    def test_duplicate_headers_are_rejected(self):
        path = self.write_csv("time_s,setpoint,setpoint,output\n0,0,0,0\n1,1,1,1\n2,1,1,1\n")
        with self.assertRaisesRegex(ValueError, "exactly one"):
            analyze(path)

    def test_malformed_csv_is_rejected(self):
        path = self.write_csv('time_s,setpoint,output\n0,0,"open\n')
        with self.assertRaises(csv.Error):
            analyze(path)

    def test_cli_prints_json(self):
        path = self.write_csv("time_s,setpoint,output\n0,0,0\n1,1,0\n2,1,1\n3,1,1\n")
        self.assertEqual(main([str(path), "--json"]), 0)

    def test_cli_marks_unsettled_response_without_appending_units(self):
        path = self.write_csv(
            "time_s,setpoint,output\n"
            "0,0,0\n1,1,0\n2,1,0.5\n3,1,1.2\n4,1,0.8\n5,1,1.2\n"
        )
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main([str(path), "--tail-fraction", "0.4"]), 0)
        self.assertIn("Settling time: not settled\n", output.getvalue())
        self.assertNotIn("not settled s", output.getvalue())

    def test_cli_returns_error_for_missing_file(self):
        self.assertEqual(main(["/missing/step-response.csv"]), 2)


if __name__ == "__main__":
    unittest.main()
