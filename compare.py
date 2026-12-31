#!/usr/bin/env python3
"""Descriptive pairwise comparison of known-eligible completion bounds only."""
from __future__ import annotations
import argparse
import csv
import json
from fractions import Fraction
from math import gcd
from pathlib import Path
from audit import audit, load_csv

RULES = ("eligibility-gate", "completion-bounds", "comparability-review")

def count_bounds(group):
    c = group["known_eligible"]
    return c["complete"], c["complete"] + c["unknown"], c["total"]

def ceildiv(n, d):
    return (n + d - 1) // d

def common_value_exists(a, b):
    """Finite equality test when both denominators are positive.

    x / n = y / m iff x = k*n/g and y = k*m/g for an integer k,
    where g = gcd(n, m). Test intersection of the feasible k sets.
    """
    s, t, n = a
    u, v, m = b
    if n <= 0 or m <= 0:
        raise ValueError("undefined denominator")
    g = gcd(n, m)
    p, q = n // g, m // g
    lo = max(ceildiv(s, p), ceildiv(u, q))
    hi = min(t // p, v // q)
    return lo <= hi

def compare(rows, left, right):
    """Use the existing audited ledger to derive partial-identification bounds."""
    if left == right:
        raise ValueError("choose distinct groups")
    groups = audit(rows)["groups"]
    if left not in groups or right not in groups:
        raise ValueError("both group labels must occur in the audited ledger")
    l, r = groups[left], groups[right]
    a, b = count_bounds(l), count_bounds(r)
    lo_l, hi_l, n = a
    lo_r, hi_r, m = b
    observed_l, observed_r = l["observed_completion"], r["observed_completion"]
    observed_gap = (str(Fraction(observed_l) - Fraction(observed_r))
                    if observed_l is not None and observed_r is not None else None)
    out = {
        "schema_version": "1",
        "left": {"group": left, "audit": l},
        "right": {"group": right, "audit": r},
        "observed_left_minus_right": observed_gap,
        "known_eligible_left_minus_right_bounds": {"lower": None, "upper": None},
        "feasible_completion_relations": None,
        "comparison_status": "undefined_known_eligible_denominator",
        "rule_card_ids": list(RULES),
        "scope": (
            "Descriptive arithmetic on two distinct groups' known eligible rows. "
            "Unknown eligibility is excluded, including records with documented completion. "
            "Bounds are attainable extremes, not confidence intervals; intermediate "
            "fractions may be impossible. No assertion of actual equality, "
            "quality ranking, population inference, or a causal effect. "
            "Confirm common opportunity definitions and observation windows separately."
        ),
        "evidence_scope": (
            "Rule-card identifiers link concepts in this pack; this calculator is not "
            "a Knolo receipt and does not verify the input or the comparability assumptions."
        ),
    }
    if not n or not m:
        return out
    low = Fraction(lo_l, n) - Fraction(hi_r, m)
    high = Fraction(hi_l, n) - Fraction(lo_r, m)
    relations = []
    if low < 0:
        relations.append("left_lower")
    if common_value_exists(a, b):
        relations.append("equal")
    if high > 0:
        relations.append("left_higher")
    out.update({
        "known_eligible_left_minus_right_bounds": {"lower": str(low), "upper": str(high)},
        "feasible_completion_relations": relations,
        "comparison_status": "arithmetic_bounds_only",
    })
    return out

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--left", required=True)
    p.add_argument("--right", required=True)
    args = p.parse_args()
    try:
        result = compare(load_csv(args.input), args.left, args.right)
    except (ValueError, OSError, csv.Error) as e:
        p.exit(2, f"Invalid comparison: {e}\n")
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
