"""Run from the repository root with python3 -m unittest discover -s tests."""
import itertools
import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/cv-scoring-ru/scripts/score.py"
api = runpy.run_path(str(SCRIPT))
score = api["score"]


def evaluate(must, nice=()):
    return score({"must": list(must), "nice": list(nice)})


class TestScoring(unittest.TestCase):
    def test_known(self):
        r = evaluate(["met", "partial"], ["met", "unmet"])
        self.assertEqual(r["talantix_possible"], ["Можно рассмотреть"])
        self.assertEqual(r["workable_scenario"]["percent_min"], 66.7)
        self.assertEqual(r["workable_scenario"]["percent_max"], 66.7)

    def test_bucket(self):
        for states, expected in [
            (["met"], "Подходит"),
            (["partial"], "Можно рассмотреть"),
            (["partial", "partial"], "Не сейчас"),
            (["unmet", "unknown"], "Не сейчас"),
        ]:
            with self.subTest(states=states):
                self.assertEqual(evaluate(states, ["unmet"])["talantix_possible"], [expected])

    def test_no_must(self):
        r = evaluate([], ["partial"])
        self.assertEqual(r["talantix_possible"], [])
        self.assertEqual(r["workable_scenario"]["percent_min"], 50)

    def test_reference_example(self):
        r = evaluate(["met", "met", "partial"], ["met", "unknown"])
        self.assertEqual(r["workable_scenario"], {
            "points_min": 6, "points_max": 7, "out_of": 8,
            "percent_min": 75, "percent_max": 87.5,
        })
        self.assertEqual(r["talantix_possible"], ["Можно рассмотреть"])

    def test_hard_cutoff(self):
        r = evaluate(["binary_unknown", "met", "met"], ["unknown"])
        self.assertEqual(r["talantix_possible"], ["Подходит", "Не сейчас"])
        self.assertEqual(r["workable_scenario"]["percent_min"], 57.1)

    def test_all_resolutions(self):
        # Exhaustively compare possible categories and raw bounds to concrete completions.
        concrete = ("met", "partial", "unmet")
        for values in itertools.product(concrete + ("unknown", "binary_unknown"), repeat=5):
            out = evaluate(values[:3], values[3:])
            options = {"unknown": concrete, "binary_unknown": ("met", "unmet")}
            choices = [options.get(v, [v]) for v in values]
            buckets, points = set(), []
            for state in itertools.product(*choices):
                low = state[:3].count("partial")
                if "unmet" in state[:3] or low > 1:
                    buckets.add("Не сейчас")
                else:
                    buckets.add("Можно рассмотреть" if low else "Подходит")
                points.append(sum(w * {"met": 1, "partial": .5, "unmet": 0}[v]
                                  for w, v in zip((2, 2, 2, 1, 1), state)))
            self.assertEqual(set(out["talantix_possible"]), buckets)
            self.assertEqual(out["workable_scenario"]["points_min"], min(points))
            self.assertEqual(out["workable_scenario"]["points_max"], max(points))

    def test_invalid_input(self):
        for item in [None, {}, {"must": [], "nice": []}, {"must": "met", "nice": []},
                     {"must": ["yes"], "nice": []}, {"must": [None], "nice": []},
                     {"must": ["met"], "nice": [], "other": 1}]:
            with self.assertRaises(ValueError):
                score(item)

    def test_cli(self):
        raw = '{"must":["met"],"nice":["partial"]}'
        ok = subprocess.run([sys.executable, str(SCRIPT)], input=raw,
                            text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(ok.stdout), score(json.loads(raw)))

    def test_invalid_cli_never_echoes_input(self):
        for raw in ['{"must":[],"must":["met"],"nice":[]}', 'SENSITIVE_TEST',
                    '{"must":["SENSITIVE_TEST"],"nice":[]}']:
            bad = subprocess.run([sys.executable, str(SCRIPT)], input=raw,
                                 text=True, capture_output=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(bad.stdout)
            self.assertNotIn("SENSITIVE_TEST", bad.stderr)


if __name__ == "__main__":
    unittest.main()
