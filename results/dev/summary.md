# Results (dev, 64 problems)

## Accuracy and compute

| condition | accuracy | 95% CI | tokens/problem | calls/problem | s/problem | no number |
|---|---|---|---|---|---|---|
| B0 | 0.312 | [0.203, 0.438] | 858 (gen 676) | 1.00 | 1.5 | 0.031 |
| B1 | 0.344 | [0.234, 0.453] | 6968 (gen 5512) | 8.00 | 10.0 | 0.000 |
| B2 | 0.266 | [0.156, 0.375] | 1940 (gen 728) | 2.03 | 2.5 | 0.031 |
| B3 | 0.141 | [0.062, 0.234] | 510 (gen 317) | 1.00 | 1.4 | 0.219 |
| B4 | 0.219 | [0.125, 0.328] | 1948 (gen 1300) | 2.41 | 4.7 | 0.078 |
| P-0 | 0.250 | [0.141, 0.359] | 5372 (gen 1952) | 2.20 | 15.1 | 0.031 |
| P-D | 0.250 | [0.156, 0.359] | 6247 (gen 2265) | 2.41 | 18.5 | 0.047 |
| P-L | 0.250 | [0.156, 0.359] | 7061 (gen 2438) | 2.73 | 21.7 | 0.047 |
| P | 0.281 | [0.172, 0.391] | 7109 (gen 2436) | 2.73 | 22.2 | 0.047 |

## Accuracy under other grading tolerances (1 % is the pre-declared rule)

| condition | 0.5 % | 1 % | 2 % | 5 % |
|---|---|---|---|---|
| B0 | 0.297 | 0.312 | 0.344 | 0.375 |
| B1 | 0.344 | 0.344 | 0.375 | 0.422 |
| B2 | 0.250 | 0.266 | 0.297 | 0.328 |
| B3 | 0.141 | 0.141 | 0.156 | 0.188 |
| B4 | 0.203 | 0.219 | 0.219 | 0.266 |
| P-0 | 0.219 | 0.250 | 0.250 | 0.297 |
| P-D | 0.219 | 0.250 | 0.250 | 0.297 |
| P-L | 0.219 | 0.250 | 0.250 | 0.297 |
| P | 0.250 | 0.281 | 0.281 | 0.328 |

## P versus each baseline (paired by problem)

| baseline | P - baseline | 95% CI | only P right | only baseline right | p (McNemar) | p (Holm) |
|---|---|---|---|---|---|---|
| B0 | -0.031 | [-0.141, +0.078] | 6 | 8 | 0.791 | 1.000 |
| B1 | -0.062 | [-0.156, +0.031] | 3 | 7 | 0.344 | 1.000 |
| B2 | +0.016 | [-0.094, +0.125] | 7 | 6 | 1.000 | 1.000 |
| B3 | +0.141 | [+0.047, +0.234] | 10 | 1 | 0.012 | 0.059 |
| B4 | +0.062 | [-0.047, +0.172] | 8 | 4 | 0.388 | 1.000 |

## P-0: checks as error detectors (first attempt)

First-attempt accuracy 0.250. The first attempt produced a usable answer and a formula that ran on 0.672 of problems. Statistics below use those 43 answers; the limit check could not evaluate at least one case on 0.093 of them. The formula reproduces the boxed answer on 0.558 of them; plain-number formulas (uncheckable): 0.047.

Why the other first attempts could not be checked: formula keeps symbols without a value 7, formula code indented (IndentationError) 6, no readable JSON plan 3, plan value not a number 2, formula program failed 2, unit not readable 1. No boxed answer: 5.

First reply identical to P's on 32 problems; final answer differs from P's on 12.

| detector | fires on | precision | recall | lift |
|---|---|---|---|---|
| dimension check | 0.233 (10) | 0.700 | 0.219 | 0.94 |
| limit check | 0.744 (32) | 0.719 | 0.719 | 0.97 |
| either check | 0.791 (34) | 0.735 | 0.781 | 0.99 |
| formula mismatch | 0.442 (19) | 0.842 | 0.500 | 1.13 |
| any signal | 0.837 (36) | 0.750 | 0.844 | 1.01 |

Base error rate of those answers: 0.744 (a useful detector has precision above it).

Revised 41 problems: repaired (wrong->right) 0, harmed (right->wrong) 0. A revision changed the numerical answer on 5 of them; on 1 a later attempt had the right answer when the first did not.
38 of 77 revision replies repeated the previous reply character for character.
Abstaining on flagged answers: coverage 0.438, accuracy on answered 0.321 (vs 0.250 answering all).

## P-D: checks as error detectors (first attempt)

First-attempt accuracy 0.250. The first attempt produced a usable answer and a formula that ran on 0.656 of problems. Statistics below use those 42 answers; the limit check could not evaluate at least one case on 0.119 of them. The formula reproduces the boxed answer on 0.548 of them; plain-number formulas (uncheckable): 0.071.

Why the other first attempts could not be checked: formula code indented (IndentationError) 6, formula keeps symbols without a value 6, no readable JSON plan 4, formula program failed 4, plan value not a number 2. No boxed answer: 5.

First reply identical to P's on 30 problems; final answer differs from P's on 11.

| detector | fires on | precision | recall | lift |
|---|---|---|---|---|
| dimension check | 0.262 (11) | 0.727 | 0.258 | 0.99 |
| limit check | 0.619 (26) | 0.692 | 0.581 | 0.94 |
| either check | 0.762 (32) | 0.719 | 0.742 | 0.97 |
| formula mismatch | 0.452 (19) | 0.842 | 0.516 | 1.14 |
| any signal | 0.810 (34) | 0.735 | 0.806 | 1.00 |

Base error rate of those answers: 0.738 (a useful detector has precision above it).

Revised 47 problems: repaired (wrong->right) 0, harmed (right->wrong) 0. A revision changed the numerical answer on 6 of them; on 0 a later attempt had the right answer when the first did not.
47 of 90 revision replies repeated the previous reply character for character.
Abstaining on flagged answers: coverage 0.328, accuracy on answered 0.381 (vs 0.250 answering all).

## P-L: checks as error detectors (first attempt)

First-attempt accuracy 0.250. The first attempt produced a usable answer and a formula that ran on 0.719 of problems. Statistics below use those 46 answers; the limit check could not evaluate at least one case on 0.087 of them. The formula reproduces the boxed answer on 0.565 of them; plain-number formulas (uncheckable): 0.087.

Why the other first attempts could not be checked: formula code indented (IndentationError) 5, formula keeps symbols without a value 5, no readable JSON plan 3, formula program failed 3, plan value not a number 2. No boxed answer: 5.

First reply identical to P's on 38 problems; final answer differs from P's on 9.

| detector | fires on | precision | recall | lift |
|---|---|---|---|---|
| dimension check | 0.261 (12) | 0.667 | 0.242 | 0.93 |
| limit check | 0.761 (35) | 0.686 | 0.727 | 0.96 |
| either check | 0.848 (39) | 0.692 | 0.818 | 0.97 |
| formula mismatch | 0.435 (20) | 0.850 | 0.515 | 1.18 |
| any signal | 0.891 (41) | 0.707 | 0.879 | 0.99 |

Base error rate of those answers: 0.717 (a useful detector has precision above it).

Revised 56 problems: repaired (wrong->right) 0, harmed (right->wrong) 0. A revision changed the numerical answer on 6 of them; on 0 a later attempt had the right answer when the first did not.
53 of 111 revision replies repeated the previous reply character for character.
Abstaining on flagged answers: coverage 0.156, accuracy on answered 0.400 (vs 0.250 answering all).

## P: checks as error detectors (first attempt)

First-attempt accuracy 0.281. The first attempt produced a usable answer and a formula that ran on 0.625 of problems. Statistics below use those 40 answers; the limit check could not evaluate at least one case on 0.100 of them. The formula reproduces the boxed answer on 0.575 of them; plain-number formulas (uncheckable): 0.075.

Why the other first attempts could not be checked: formula keeps symbols without a value 7, formula code indented (IndentationError) 6, no readable JSON plan 4, formula program failed 4, plan value not a number 3. No boxed answer: 5.

| detector | fires on | precision | recall | lift |
|---|---|---|---|---|
| dimension check | 0.225 (9) | 0.667 | 0.214 | 0.95 |
| limit check | 0.650 (26) | 0.615 | 0.571 | 0.88 |
| either check | 0.750 (30) | 0.667 | 0.714 | 0.95 |
| formula mismatch | 0.425 (17) | 0.824 | 0.500 | 1.18 |
| any signal | 0.800 (32) | 0.688 | 0.786 | 0.98 |

Base error rate of those answers: 0.700 (a useful detector has precision above it).

Revised 56 problems: repaired (wrong->right) 0, harmed (right->wrong) 0. A revision changed the numerical answer on 5 of them; on 0 a later attempt had the right answer when the first did not.
55 of 111 revision replies repeated the previous reply character for character.
Abstaining on flagged answers: coverage 0.156, accuracy on answered 0.300 (vs 0.281 answering all).
