---
name: completion-bounds
description: Compute the eligible completion numerator, observed ratio, documentation coverage and uncertainty bounds without coding missing outcomes as failures.
---
# Completion bounds — label the conditional metric

Let E count known eligible opportunities. Their completion states give S (documented complete), F (documented incomplete), and U (unknown completion). Check E = S + F + U.

The observed completion ratio S/(S+F) is conditional on documented completion status. It is undefined when S+F=0. The documentation coverage is (S+F)/E. Among known eligible opportunities, the lowest possible completion proportion is S/E and the highest is (S+U)/E if unknown outcomes can be either complete or incomplete. Both endpoints are undefined when E=0. These are deterministic missing-outcome bounds, not statistical confidence intervals, model estimates, or causal effects.

Do not report S/E alone as the confirmed underlying completion rate when U>0: it is the documented-complete fraction, also the lower bound under those assumptions. Do not treat the upper endpoint as a prediction. Show S, F, U, E beside the proportions. Unknown eligibility remains outside this bound.
