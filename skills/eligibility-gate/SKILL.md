---
name: eligibility-gate
description: Validate the eligibility-state ledger before reporting a completion percentage from a service audit.
---
# Eligibility gate — classify before counting

One row is one uniquely identified opportunity to perform a specified service or process. Confirm that the observation window and the opportunity definition agree across groups. Never silently remove duplicate opportunity identifiers: the export must be corrected or reconciled first. A count of rows is not automatically a count of distinct people.

Use two separate fields. Eligibility is eligible, ineligible, or unknown. Completion is complete, incomplete, unknown, or not_applicable. Known ineligible opportunities must be not_applicable. Known eligible opportunities cannot be not_applicable. Unknown eligibility must not be treated as either eligible or ineligible, even if a completion observation exists. A blank or unrecognized state fails validation; unknown is explicit.

The reported denominator is the number of *known eligible* opportunities, not all rows. Keep unknown eligibility as a separately reported count with its recorded completion states; do not infer eligibility from completion. Report known ineligible opportunities separately. An explicit incomplete outcome is not the same as an unobserved outcome.
