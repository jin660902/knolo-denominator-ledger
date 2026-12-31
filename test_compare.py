"""Independent finite enumeration verifies exact pairwise bounds and relations."""
import itertools
import json
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from audit import load_csv
from compare import compare

ROOT = Path(__file__).resolve().parent

def rows(group, complete, incomplete, unknown, eligibility="eligible"):
    return [
        {"id": f"{group}-{eligibility}-{i}", "group": group,
         "eligibility": eligibility, "completion": done}
        for i, done in enumerate(["complete"] * complete
                                 + ["incomplete"] * incomplete
                                 + ["unknown"] * unknown)
    ]

def triples(max_n):
    for n in range(1, max_n + 1):
        for s in range(n + 1):
            for f in range(n - s + 1):
                yield (s, f, n - s - f)

class ComparisonTests(unittest.TestCase):
    def test_existing_fixture(self):
        got = compare(load_csv(ROOT / "fixtures/opportunities.csv"), "North", "South")
        self.assertEqual(got["observed_left_minus_right"], "0")
        self.assertEqual(got["known_eligible_left_minus_right_bounds"],
                         {"lower": "-1/8", "upper": "3/8"})
        self.assertEqual(got["feasible_completion_relations"],
                         ["left_lower", "equal", "left_higher"])

    def test_all_small_integer_count_pairs(self):
        cases = list(triples(6))
        self.assertEqual(len(cases), 83)
        total = 0
        for a, b in itertools.product(cases, repeat=2):
            d = compare(rows("L", *a) + rows("R", *b), "L", "R")
            # Independent exhaustive enumeration of candidate complete counts;
            # no gcd, no endpoint formula, no implementation helper.
            vals = {Fraction(a[0] + x, sum(a)) - Fraction(b[0] + y, sum(b))
                    for x in range(a[2] + 1) for y in range(b[2] + 1)}
            self.assertEqual(d["known_eligible_left_minus_right_bounds"],
                             {"lower": str(min(vals)), "upper": str(max(vals))}, (a,b))
            order = []
            if any(v < 0 for v in vals):
                order.append("left_lower")
            if 0 in vals:
                order.append("equal")
            if any(v > 0 for v in vals):
                order.append("left_higher")
            self.assertEqual(d["feasible_completion_relations"], order, (a,b))
            total += 1
        self.assertEqual(total, 6889)

    def test_overlap_does_not_imply_equality(self):
        # Left fixed 1/2, right either 1/3 or 2/3: both directions, never equality.
        got = compare(rows("L", 1, 1, 0) + rows("R", 1, 1, 1), "L", "R")
        self.assertEqual(got["known_eligible_left_minus_right_bounds"],
                         {"lower": "-1/6", "upper": "1/6"})
        self.assertEqual(got["feasible_completion_relations"], ["left_lower", "left_higher"])

    def test_unknown_eligibility_not_reclassified(self):
        core = rows("L", 1, 0, 0) + rows("R", 0, 1, 0)
        got = compare(core + rows("R", 17, 0, 2, eligibility="unknown"), "L", "R")
        self.assertEqual(got["known_eligible_left_minus_right_bounds"],
                         {"lower": "1", "upper": "1"})
        self.assertEqual(got["feasible_completion_relations"], ["left_higher"])
        self.assertEqual(got["right"]["audit"]["unknown_eligibility"]["total"], 19)

    def test_undefined_group(self):
        got = compare(rows("L", 1,0,0,"unknown") + rows("R", 1,0,0), "L", "R")
        self.assertEqual(got["comparison_status"], "undefined_known_eligible_denominator")
        self.assertIsNone(got["observed_left_minus_right"])
        self.assertIsNone(got["feasible_completion_relations"])

    def test_all_missing_observed_not_zero(self):
        got = compare(rows("L", 0,0,2) + rows("R", 0,0,3), "L", "R")
        self.assertIsNone(got["observed_left_minus_right"])
        self.assertEqual(got["known_eligible_left_minus_right_bounds"],
                         {"lower": "-1", "upper": "1"})
        self.assertEqual(got["feasible_completion_relations"],
                         ["left_lower", "equal", "left_higher"])

    def test_invalid_groups_and_duplicate(self):
        data = rows("L",1,1,0) + rows("R",0,1,0)
        with self.assertRaisesRegex(ValueError, "distinct"):
            compare(data,"L","L")
        with self.assertRaisesRegex(ValueError, "occur"):
            compare(data,"L","missing")
        with self.assertRaisesRegex(ValueError,"duplicate"):
            compare(data+[data[0]],"L","R")

    def test_cli(self):
        cmd = [sys.executable, "-B", str(ROOT/"compare.py"),
               str(ROOT/"fixtures/opportunities.csv"), "--left", "North", "--right"]
        p = subprocess.run(cmd+["South"], capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout)["known_eligible_left_minus_right_bounds"],
                         {"lower":"-1/8","upper":"3/8"})
        p = subprocess.run(cmd+["Nowhere"], capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode,2)
        self.assertEqual(p.stdout,"")
        self.assertIn("Invalid comparison",p.stderr)

if __name__ == "__main__":
    unittest.main()
