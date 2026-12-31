#!/usr/bin/env python3
"""Auditable, deterministic service-opportunity completion report; synthetic demo."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict, Counter
from fractions import Fraction
from pathlib import Path
from typing import Iterable

FIELDS = ("id", "group", "eligibility", "completion")
STATES = ("complete", "incomplete", "unknown")
VALID = {
    "eligible": frozenset(STATES),
    "unknown": frozenset(STATES),
    "ineligible": frozenset({"not_applicable"}),
}


def ratio(n: int, d: int) -> str | None:
    return str(Fraction(n, d)) if d else None


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("expected CSV header: " + ",".join(FIELDS))
        return list(reader)


def audit(rows: Iterable[dict[str, str]]) -> dict:
    grouped = defaultdict(Counter)
    ids = set()
    for i, row in enumerate(rows, 2):
        if set(row) != set(FIELDS) or any(
            not isinstance(row[k], str) or not row[k].strip()
            or row[k] != row[k].strip()
            for k in FIELDS
        ):
            raise ValueError(f"row {i}: missing, extra or padded field")
        identifier, group, eligible, done = (row[k] for k in FIELDS)
        if identifier in ids:
            raise ValueError(f"row {i}: duplicate opportunity identifier {identifier}")
        ids.add(identifier)
        if eligible not in VALID or done not in VALID[eligible]:
            raise ValueError(f"row {i}: contradictory or unrecognized status")
        grouped[group][eligible, done] += 1

    reports = {}
    for group, c in sorted(grouped.items()):
        s, f, u = (c["eligible", v] for v in STATES)
        e = s + f + u
        x = {v: c["unknown", v] for v in STATES}
        excluded = c["ineligible", "not_applicable"]
        reports[group] = {
            "opportunities": sum(c.values()),
            "known_eligible": {"total": e, "complete": s, "incomplete": f, "unknown": u},
            "known_ineligible": excluded,
            "unknown_eligibility": {"total": sum(x.values()), **x},
            "observed_completion": ratio(s, s + f),
            "documentation_coverage": ratio(s + f, e),
            "known_eligible_completion_bounds": {
                "lower": ratio(s, e), "upper": ratio(s + u, e)
            },
            "flag_outcome_missing": u > 0,
            "flag_eligibility_unknown": sum(x.values()) > 0,
            "rule_card_ids": ["eligibility-gate", "completion-bounds", "comparability-review"],
        }
    return {
        "schema_version": "1",
        "groups": reports,
        "metric_definition": (
            "Observed completion is conditional on documented completion status. "
            "Bounds are deterministic over unknown outcomes among known eligible opportunities; "
            "unknown eligibility is reported separately. A null ratio is undefined."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        report = audit(load_csv(args.input))
    except (ValueError, OSError, csv.Error) as error:
        parser.exit(2, f"Invalid input: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
