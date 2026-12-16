import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SCENARIO = HERE / "exercise.example.json"
CHOICES = HERE / "decisions.example.json"


def cli(*args):
    return subprocess.run(
        [sys.executable, "-B", str(HERE / "tabletop.py"), *map(str, args)],
        text=True, capture_output=True, timeout=5
    )


def entries():
    return json.loads(CHOICES.read_text(encoding="utf-8"))


class TabletopTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def save(self, name, data):
        path = self.temp / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_brief_does_not_reveal_injects(self):
        result = cli("brief", SCENARIO)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Northbank Housing", result.stdout)
        self.assertIn("Privacy adviser", result.stdout)
        self.assertNotIn("second export", result.stdout)

    def test_next_shows_only_first_unanswered_and_hides_points(self):
        first = cli("next", SCENARIO, "--elapsed", 45)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("[intake]", first.stdout)
        self.assertIn("record-and-assign", first.stdout)
        self.assertNotIn("[contain]", first.stdout)
        self.assertNotIn("2/2", first.stdout)

    def test_minute_gate_and_exact_boundary(self):
        path = self.save("log.json", entries()[:1])
        early = cli("next", SCENARIO, "--decisions", path, "--elapsed", 11)
        due = cli("next", SCENARIO, "--decisions", path, "--elapsed", 12)
        self.assertEqual((early.returncode, due.returncode), (0, 0))
        self.assertIn("No further inject", early.stdout)
        self.assertIn("T+12 [contain]", due.stdout)
        self.assertNotIn("[update]", due.stdout)

    def test_worked_report_explains_less_effective_choice(self):
        result = cli("report", SCENARIO, "--decisions", CHOICES)
        self.assertEqual(result.returncode, 0, result.stderr)
        for phrase in ("4/4", "7/8", "Operator reasoning", "Facilitator feedback (1/2)", "Improvement log"):
            self.assertIn(phrase, result.stdout)
        self.assertNotIn("Incomplete exercise", result.stdout)

    def test_partial_report_scores_only_recorded_choices(self):
        path = self.save("log.json", entries()[:1])
        result = cli("report", SCENARIO, "--decisions", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1/4", result.stdout)
        self.assertIn("2/2 points across recorded decisions", result.stdout)
        self.assertIn("Incomplete exercise", result.stdout)
        self.assertNotIn("T+12", result.stdout)

    def test_next_after_all_decisions(self):
        result = cli("next", SCENARIO, "--decisions", CHOICES, "--elapsed", 60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("All injects have decisions", result.stdout)

    def test_rejects_duplicate_or_out_of_order_decisions(self):
        first, second = entries()[:2]
        for malformed in ([second], [first, first]):
            with self.subTest(malformed=malformed):
                path = self.save("bad-log.json", malformed)
                result = cli("report", SCENARIO, "--decisions", path)
                self.assertEqual(result.returncode, 2)
                self.assertIn("record once, in order", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_rejects_future_decision_or_elapsed_behind_log(self):
        first, second = entries()[:2]
        path = self.save("early.json", [first, dict(second, at_minute=10)])
        early = cli("report", SCENARIO, "--decisions", path)
        path = self.save("late.json", [first, second])
        behind = cli("next", SCENARIO, "--decisions", path, "--elapsed", 13)
        for result in (early, behind):
            self.assertEqual(result.returncode, 2)
            self.assertIn("before", result.stderr)

    def test_rejects_invalid_choice_reason_and_minute(self):
        for patch, error in [
            ({"choice": "invented"}, "unrecognized choice"),
            ({"reason": " "}, "nonempty single-line reason"),
            ({"reason": "first\u2028second"}, "nonempty single-line reason"),
            ({"at_minute": True}, "decision time"),
        ]:
            with self.subTest(patch=patch):
                path = self.save("bad-log.json", [dict(entries()[0], **patch)])
                result = cli("report", SCENARIO, "--decisions", path)
                self.assertEqual(result.returncode, 2)
                self.assertIn(error, result.stderr)

    def test_invalid_scenario_rubric_is_not_accepted(self):
        bad = json.loads(SCENARIO.read_text(encoding="utf-8"))
        bad["injects"][0]["options"]["record-and-assign"]["points"] = 3
        path = self.save("bad-scenario.json", bad)
        result = cli("brief", path)
        self.assertEqual(result.returncode, 2)
        self.assertIn("points must be 0, 1 or 2", result.stderr)

    def test_report_reasons_are_printed_as_literal_markdown_text(self):
        path = self.save("log.json", [dict(entries()[0], reason="See <example> and **check** the facts.")])
        result = cli("report", SCENARIO, "--decisions", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(r"See \<example\> and \*\*check\*\* the facts", result.stdout)


if __name__ == "__main__":
    unittest.main()
