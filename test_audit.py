#!/usr/bin/env python3
import csv
import itertools
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from audit import audit, load_csv


def row(i, eligibility, completion, group="X"):
    return {"id": str(i), "group": group, "eligibility": eligibility, "completion": completion}


class AuditTests(unittest.TestCase):
    def test_fixture_exact(self):
        groups = audit(load_csv(Path(__file__).parent / "fixtures" / "opportunities.csv"))["groups"]
        n, s = groups["North"], groups["South"]
        self.assertEqual(n["observed_completion"], "3/4")
        self.assertEqual(s["observed_completion"], "3/4")
        self.assertEqual(n["documentation_coverage"], "1")
        self.assertEqual(s["documentation_coverage"], "1/2")
        self.assertEqual(n["known_eligible_completion_bounds"], {"lower": "3/4", "upper": "3/4"})
        self.assertEqual(s["known_eligible_completion_bounds"], {"lower": "3/8", "upper": "7/8"})
        self.assertEqual(n["unknown_eligibility"]["total"], 1)
        self.assertEqual(s["unknown_eligibility"], {"total": 2, "complete": 1, "incomplete": 0, "unknown": 1})

    def test_missing_eligibility_and_undefined(self):
        records = [row(1, "unknown", "complete"), row(2, "ineligible", "not_applicable")]
        g = audit(records)["groups"]["X"]
        self.assertEqual(g["known_eligible"]["total"], 0)
        self.assertEqual(g["unknown_eligibility"]["complete"], 1)
        self.assertIsNone(g["observed_completion"])
        self.assertIsNone(g["documentation_coverage"])
        self.assertEqual(g["known_eligible_completion_bounds"], {"lower": None, "upper": None})

    def test_all_unknown_completion(self):
        g = audit([row(1,"eligible","unknown")])["groups"]["X"]
        self.assertIsNone(g["observed_completion"])
        self.assertEqual(g["documentation_coverage"], "0")
        self.assertEqual(g["known_eligible_completion_bounds"], {"lower": "0", "upper": "1"})

    def test_no_silent_duplicates(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit([row(1,"eligible","complete"),row(1,"eligible","incomplete","Y")])

    def test_invalid_states_and_fields(self):
        for a, b in [("eligible", "not_applicable"), ("ineligible", "complete"),
                     ("unknown", "not_applicable"), ("unknown", ""), ("eligible", "no"),
                     ("", "complete")]:
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                audit([row(1, a, b)])
        with self.assertRaises(ValueError):
            audit([dict(row(1,"eligible","complete"), extra="bad")])
        with self.assertRaises(ValueError):
            audit([row(" 1","eligible","complete")])

    def test_eligibility_states(self):
        for a in ["eligible", "ineligible", "unknown"]:
            for b in ["complete", "incomplete", "unknown", "not_applicable"]:
                valid = ((b == "not_applicable") == (a == "ineligible"))
                if valid:
                    audit([row(1, a, b)])
                else:
                    with self.assertRaises(ValueError):
                        audit([row(1, a, b)])

    def test_bounds_match_independent_enumeration(self):
        cases = 0
        for e in range(1, 8):
            for xs in itertools.product(["complete", "incomplete", "unknown"], repeat=e):
                g = audit([row(i+1,"eligible",s) for i,s in enumerate(xs)])["groups"]["X"]
                realizations = [
                    Fraction(sum(t), e) for t in itertools.product(
                        *[(1,) if x=="complete" else (0,) if x=="incomplete" else (0,1) for x in xs])
                ]
                b = g["known_eligible_completion_bounds"]
                self.assertEqual(Fraction(b["lower"]), min(realizations))
                self.assertEqual(Fraction(b["upper"]), max(realizations))
                cases += 1
        self.assertEqual(cases, 3279)

    def test_row_order_invariance(self):
        rows = load_csv(Path(__file__).parent / "fixtures" / "opportunities.csv")
        expected = audit(rows)
        rng = random.Random(63483)
        for _ in range(50):
            rng.shuffle(rows)
            self.assertEqual(audit(rows), expected)

    def test_strict_csv_syntax_and_cli(self):
        with tempfile.TemporaryDirectory(prefix="audit-csv-test-", dir=Path(__file__).parent) as tmp:
            path = Path(tmp) / "sample.csv"
            path.write_text('id,group,eligibility,completion\nu,"North, check",eligible,complete\n', encoding="utf-8")
            self.assertEqual(audit(load_csv(path))["groups"]["North, check"]["observed_completion"], "1")
            path.write_text('id,group,eligibility,completion\nu,North,eligible,"complete', encoding="utf-8")
            with self.assertRaises(csv.Error):
                load_csv(path)
            result = subprocess.run([sys.executable, "-B", str(Path(__file__).parent / "audit.py"), str(path)],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Invalid input:", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_empty(self):
        self.assertEqual(audit([])["groups"], {})


if __name__ == "__main__":
    unittest.main()
