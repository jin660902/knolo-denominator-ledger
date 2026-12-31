# Denominator Ledger · three rule cards, one reproducible audit

**Both sites report 75% completion. Only one has complete outcome documentation.**

An assistant summarizing a service-quality dashboard can retrieve the right rule, but still make the wrong comparison. Denominator Ledger is a portable Knolo Knowledge Image for tri-state eligibility and completion audits. It preserves known ineligibility, uncertain eligibility, explicit non-completion, and missing completion as distinct concepts. A small deterministic companion checks a synthetic ledger and produces exact fractions rather than letting a plausible sentence hide the denominator.

![Two synthetic groups have 75% observed completion. Among known eligible opportunities North's possible completion interval is 75% to 75%; South's is 37.5% to 87.5%. Outcome documentation coverage is 100% vs 50%.](comparison.svg)

## A result worth checking

| Synthetic group | Known eligible | Complete | Incomplete | Unknown completion | Observed completion | Documentation coverage | Possible completion among known eligible |
|---|---:|---:|---:|---:|---:|---:|---|
| North | 4 | 3 | 1 | 0 | 3/4 | 4/4 | 3/4 **to** 3/4 |
| South | 8 | 3 | 1 | 4 | 3/4 | 4/8 | 3/8 **to** 7/8 |

North has one and South two records with unknown eligibility, outside those intervals. Both have one ineligible opportunity. The 17 fictional opportunities do not represent people, actual facilities, or patient data.

**What the assistant should say:** both observed ratios are 75%; the outcome documentation differs. The possible underlying completion among known eligible opportunities is much less constrained in South. With this information alone, neither site should be ranked on true completion, and unknown eligibility needs separate attention. The range is a deterministic missing-outcome bound, not a confidence interval, prediction, or causal estimate.

Compare the two groups directly:

```bash
python -B compare.py fixtures/opportunities.csv --left North --right South
```

The observed gap is zero; the possible North-minus-South gap among known eligible opportunities is **−12.5 to +37.5 percentage points**. All three directions (lower, equal, higher) are feasible. The [example comparison report](fixtures/example-comparison.json) also tests whether equal completion is arithmetically possible at the two fixed integer denominators: overlapping bounds do not guarantee a feasible tie. These are attainable extrema, not every intermediate fraction. Unknown eligibility stays outside the calculation; compare common definitions and observation windows separately. The report is a calculator output, not a new Knolo receipt or a quality ranking.

## Three reusable knowledge cards

- [Eligibility gate](skills/eligibility-gate/SKILL.md) — establish a unique opportunity; handle ineligibility and explicit unknown states separately; reject contradictory states and duplicate IDs. The calculator also rejects malformed CSV syntax.
- [Completion bounds](skills/completion-bounds/SKILL.md) — preserve the known eligible denominator; label the observed and documented fractions; handle a zero denominator without inventing a number.
- [Comparability review](skills/comparability-review/SKILL.md) — compare definitions, observation windows, and documentation; report what the observed rate does not establish.

The exact same image is mounted in a separate local receiver. The receiver performed three precise MCP searches and three corresponding evidence-object reads. We exported the actual audit receipts with caller redaction and ran Knolo's independent `receipt verify` and `receipt cite` commands. A no-hit query confirmed that absent material remains absent. No hosted vector database, model API, networked inference, user records, or private transcripts are involved.

## Pinned pack

Lane 3 of the [Knolo Open-Source Challenge #294](https://github.com/HiveForensics-AI/knolo-core/issues/294).

- Image: [evidence/skills.v5](evidence/skills.v5), 9,821 bytes, 6 chunks
- SHA-256: `ef903a91c31aeb6215077568b3e4099c9b81773968a8bd4eecee550e8bcbc365`
- State root: `sha256-cc7f38a411d593dacdd3342ef2674079a3509d76867fdaebf9964d5b105f9e6a`
- Local query/read policy: [evidence/policy.json](evidence/policy.json); exported skills only
- [PIN](evidence/PIN.json) · [export evidence](evidence/export-evidence.json) · [actual MCP retrieval evidence](evidence/mcp-evidence.json) · [verification summary](evidence/verification-summary.json)

| Rule card | Actual portable receipt | CLI verify | CLI cite |
|---|---|---|---|
| Eligibility gate | [bundle](evidence/eligibility-gate.receipt.json) | [verify](evidence/eligibility-gate.verify.json) | [citation](evidence/eligibility-gate.cite.json) |
| Completion bounds | [bundle](evidence/completion-bounds.receipt.json) | [verify](evidence/completion-bounds.verify.json) | [citation](evidence/completion-bounds.cite.json) |
| Comparability review | [bundle](evidence/comparability-review.receipt.json) | [verify](evidence/comparability-review.verify.json) | [citation](evidence/comparability-review.cite.json) |

A verified receipt means that the query result and authorization decision replay against the pinned image. It is not a certificate of the input data, the actual service, a mathematical assertion, or an independent model judgment. The separate calculator and tests verify the stated example. The receipt cannot cure a malformed or incomplete ledger.

## Reproduce

On Linux with Node.js (tested 24.24.0, npm 11.21.3) and Python 3 (tested 3.12; standard library only):

```bash
sha256sum -c SHA256SUMS
npm ci --ignore-scripts --no-audit --no-fund
python -B -m unittest -v test_audit test_compare
python -B audit.py fixtures/opportunities.csv
python -B reproduce.py
```

The standalone verifier reads the frozen image and all three receipts. It checks each digest, verifies the exact expected citation outputs and confirms that modified image bytes and altered receipt pin are rejected; citing altered image bytes fails without a citation. No account or network connection is needed after installing pinned dependencies. Windows support is not asserted: the subprocess reader is portable in principle but this release was tested on Linux only.

To rebuild from original cards, export, mount an exact copy in a separate temporary HOME, perform the searches and reads, then export and verify fresh receipts:

```bash
python -B reproduce.py --fresh rebuilt-evidence
```

The command refuses to overwrite an existing evidence directory. A separate fresh rebuild produced the same image SHA and stateRoot. Receipt timestamps/identifiers may vary.

Manual use with the pinned CLI:

```bash
node node_modules/@knolo/cli/bin/knolo.mjs receipt verify evidence/completion-bounds.receipt.json --pack evidence/skills.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt cite evidence/completion-bounds.receipt.json --pack evidence/skills.v5
```

Tested: 18 automated unit tests (10 original audit and 8 comparison tests). The audit covers all 3,279 ternary outcome assignments of 1–7 known eligible opportunities with independently enumerated possible completions; 50 deterministic row permutations; explicit zero-denominator, no-observation, duplicate, inconsistent-state, malformed CSV syntax, and unknown-eligibility cases. The comparison tests independently enumerate 6,889 pairs of ternary count configurations (known eligible group sizes 1–6), checking attainable extremes and all feasible directions, and explicitly test the CLI and zero denominators. Three actual local MCP retrieved/read objects, 3 replayed receipts, 3 citations, 1 expected no-hit query; 2 altered-file verification failures and 1 refused citation. This is a reproducibility demonstration, not a benchmarking claim about real-world service quality.

## Attribution and license

Original rule cards, synthetic records, illustration, audit and comparison calculators, independent tests and verification harness were authored and tested with OpenAI ChatGPT coding-agent assistance. The human entrant is responsible for reviewing the contribution and authorizing its release; the agent is not a prize entrant. No third-party patient records, model weights, code copies, or other competitors' implementations are included. The independent bounds calculations follow directly from the stated binary-outcome assumptions. The pairwise addition uses direct endpoint subtraction and the elementary greatest-common-divisor characterization of equal rational proportions; the tests enumerate integer complete counts independently. No competing pack, code, record or visual material was copied.

The Knolo upstream software and its documented command interfaces are used as dependencies, not passed off as original work. We pinned the competition-specified @knolo/cli 6.2.11, @knolo/box 0.1.2, @knolo/mcp 0.2.4, and their actual resolved dependencies in package-lock.json. We used the upstream [sharing guide](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/pack-share-mount.md), [receipt guide](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/receipt-bundle.md), and [citation guide](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/verified-answer.md). They explain the protocol; our example and orchestration are newly written.

Apache-2.0; see [LICENSE](LICENSE). Keep confidential data outside public packs, queries, and receipts. Use this example as a starting point only; actual service metrics must follow their own definitions and eligibility rules.
