#!/usr/bin/env python3
import hashlib,json,subprocess,sys,unittest
from pathlib import Path
from context_gate import evaluate,strict_json,GROUP_FIELDS

HERE=Path(__file__).resolve().parent
# This module and its fixtures are intended to be placed alongside the original
# audit.py and compare.py, not in the pack image.
LEDGER=HERE/"fixtures"/"opportunities.csv"
MATCHED=HERE/"fixtures"/"context-matched.json"
MISALIGNED=HERE/"fixtures"/"context-period-mismatch.json"
def context():return strict_json(MATCHED.read_text(encoding="utf-8"))
def run(metadata,raw=None):
    return evaluate(LEDGER.read_bytes() if raw is None else raw,metadata,"North","South")

class ContextGateTests(unittest.TestCase):
    def test_existing_arithmetic_preserved_for_matching_declarations(self):
        out=run(context());self.assertEqual(out["status"],"DECLARATIONS_MATCH")
        c=out["comparison"]
        self.assertEqual(c["observed_left_minus_right"],"0")
        self.assertEqual(c["known_eligible_left_minus_right_bounds"],{"lower":"-1/8","upper":"3/8"})
        self.assertEqual(c["feasible_completion_relations"],["left_lower","equal","left_higher"])
        self.assertTrue(c["right"]["audit"]["flag_outcome_missing"])
        self.assertTrue(c["left"]["audit"]["flag_eligibility_unknown"])
    def test_same_csv_different_window_blocked(self):
        out=run(strict_json(MISALIGNED.read_text(encoding="utf-8")))
        self.assertEqual(out["status"],"BLOCKED_INCOMPATIBLE_CONTEXT")
        self.assertIsNone(out["comparison"])
        self.assertEqual(out["blocked_reasons"],["window_end_exclusive"])
        self.assertEqual(out["declaration_differences"][0]["left"],"2026-02-01")
    def test_each_rule_and_window_field_is_required_equal(self):
        alts=dict(opportunity_definition_id="demo.other.v2",eligibility_rule_id="demo.other.v2",
                  completion_rule_id="demo.other.v2",window_start="2026-01-02",window_end_exclusive="2026-02-02")
        for field in GROUP_FIELDS:
            with self.subTest(field=field):
                c=context(); c["groups"]["South"][field]=alts[field]; out=run(c)
                self.assertEqual(out["status"],"BLOCKED_INCOMPATIBLE_CONTEXT")
                self.assertIsNone(out["comparison"]);self.assertEqual(out["blocked_reasons"],[field])
    def test_both_fields_or_more_differ_report(self):
        c=context(); c["groups"]["South"]["eligibility_rule_id"]="different.v1"
        c["groups"]["South"]["window_end_exclusive"]="2026-04-01"
        out=run(c)
        self.assertEqual(out["blocked_reasons"],["eligibility_rule_id","window_end_exclusive"])
    def test_missing_group(self):
        c=context(); del c["groups"]["North"]
        out=run(c); self.assertEqual(out["status"],"BLOCKED_MISSING_CONTEXT")
        self.assertEqual(out["blocked_reasons"],["North"]);self.assertIsNone(out["comparison"])
    def test_each_missing_value_blocks(self):
        for g in ("North","South"):
            for field in GROUP_FIELDS:
                for method in ("absent","null","empty"):
                    with self.subTest(g=g,field=field,method=method):
                        c=context()
                        if method=="absent":del c["groups"][g][field]
                        else:c["groups"][g][field]=None if method=="null" else ""
                        out=run(c);self.assertEqual(out["status"],"BLOCKED_MISSING_CONTEXT")
                        self.assertIsNone(out["comparison"]);self.assertEqual(out["blocked_reasons"],[f"{g}.{field}"])
    def test_valid_iso_exact_window(self):
        for bad in ("2026-02-30","2026-2-1","20260101","2026-01-01T00:00:00Z"):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                c=context(); c["groups"]["North"]["window_start"]=bad; run(c)
        for bad in ("2026-01-01","2025-12-31"):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                c=context();c["groups"]["North"]["window_end_exclusive"]=bad;run(c)
    def test_stale_ledger_same_counts_reject(self):
        raw=LEDGER.read_bytes(); out=run(context(),raw+b"\n")
        self.assertEqual(out["status"],"BLOCKED_LEDGER_MISMATCH")
        self.assertIsNone(out["comparison"])
    def test_fully_undefined_no_comparison(self):
        raw=b"id,group,eligibility,completion\na,North,unknown,complete\nb,South,eligible,complete\n"
        c=context();c["ledger_sha256"]=hashlib.sha256(raw).hexdigest()
        out=run(c,raw);self.assertEqual(out["status"],"BLOCKED_UNDEFINED_DENOMINATOR")
        self.assertIsNone(out["comparison"])
    def test_strict_metadata(self):
        for bad in (True,"1",2):
            c=context(); c["version"]=bad
            with self.subTest(bad=bad),self.assertRaises(ValueError):run(c)
        for bad in (" padded","non version space",["demo"]):
            c=context(); c["groups"]["North"]["eligibility_rule_id"]=bad
            with self.subTest(bad=bad),self.assertRaises(ValueError):run(c)
        with self.assertRaises(ValueError):strict_json('{"version":1,"version":2}')
        with self.assertRaises(ValueError):strict_json('{"groups":{"North":NaN}}')
        c=context();c["groups"]["North"]["not_an_input"]="x"
        with self.assertRaises(ValueError):run(c)
    def test_cli_statuses(self):
        def execute(c):
            return subprocess.run([sys.executable,"-B",str(HERE/"context_gate.py"),str(LEDGER),"--context",str(c),
                                   "--left","North","--right","South"],capture_output=True,text=True,timeout=10)
        actual=execute(MATCHED);self.assertEqual(actual.returncode,0,actual.stderr)
        self.assertEqual(json.loads(actual.stdout)["status"],"DECLARATIONS_MATCH")
        bad=execute(MISALIGNED);self.assertEqual(bad.returncode,1,bad.stderr)
        self.assertIsNone(json.loads(bad.stdout)["comparison"])
    def test_declaration_noncausal_scope(self):
        report=run(context());self.assertIn("not prove truthful",report["scope"])
        self.assertIn("not a Knolo receipt",report["scope"])
        self.assertNotIn("approved",report["status"].lower())

if __name__=="__main__":
    unittest.main(verbosity=2)
