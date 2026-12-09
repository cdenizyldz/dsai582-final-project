# Results (test, 256 problems)

## Accuracy and compute

| condition | accuracy | 95% CI | tokens/problem | calls/problem | s/problem | no number |
|---|---|---|---|---|---|---|
| B0 | 0.320 | [0.262, 0.379] | 887 (gen 707) | 1.00 | 1.6 | 0.066 |
| B1 | 0.363 | [0.305, 0.422] | 7089 (gen 5644) | 8.00 | 10.3 | 0.000 |
| B2 | 0.316 | [0.262, 0.375] | 1846 (gen 715) | 2.00 | 1.8 | 0.066 |
| B3 | 0.211 | [0.160, 0.262] | 527 (gen 335) | 1.00 | 1.4 | 0.184 |
| B4 | 0.285 | [0.230, 0.344] | 1895 (gen 1254) | 2.39 | 4.5 | 0.051 |
| P-0 | 0.273 | [0.219, 0.328] | 5065 (gen 1846) | 2.16 | 11.4 | 0.039 |
| P-D | 0.270 | [0.215, 0.328] | 5897 (gen 2059) | 2.44 | 14.0 | 0.035 |
| P-L | 0.273 | [0.219, 0.328] | 6602 (gen 2205) | 2.71 | 16.4 | 0.039 |
| P | 0.270 | [0.215, 0.324] | 6727 (gen 2248) | 2.73 | 18.8 | 0.039 |

## Accuracy under other grading tolerances (1 % is the pre-declared rule)

| condition | 0.5 % | 1 % | 2 % | 5 % |
|---|---|---|---|---|
| B0 | 0.297 | 0.320 | 0.336 | 0.344 |
| B1 | 0.336 | 0.363 | 0.367 | 0.375 |
| B2 | 0.301 | 0.316 | 0.332 | 0.340 |
| B3 | 0.203 | 0.211 | 0.215 | 0.215 |
| B4 | 0.266 | 0.285 | 0.289 | 0.297 |
| P-0 | 0.250 | 0.273 | 0.285 | 0.297 |
| P-D | 0.246 | 0.270 | 0.281 | 0.293 |
| P-L | 0.250 | 0.273 | 0.285 | 0.297 |
| P | 0.246 | 0.270 | 0.281 | 0.293 |

## P versus each baseline (paired by problem)

| baseline | P - baseline | 95% CI | only P right | only baseline right | p (McNemar) | p (Holm) |
|---|---|---|---|---|---|---|
| B0 | -0.051 | [-0.102, +0.000] | 15 | 28 | 0.066 | 0.198 |
| B1 | -0.094 | [-0.141, -0.047] | 8 | 32 | 0.000 | 0.001 |
| B2 | -0.047 | [-0.094, +0.000] | 13 | 25 | 0.073 | 0.198 |
| B3 | +0.059 | [+0.008, +0.109] | 31 | 16 | 0.040 | 0.160 |
| B4 | -0.016 | [-0.066, +0.035] | 20 | 24 | 0.652 | 0.652 |

## P-0: checks as error detectors (first attempt)

First-attempt accuracy 0.270. The first attempt produced a usable answer and a formula that ran on 0.711 of problems. Statistics below use those 182 answers; the limit check could not evaluate at least one case on 0.077 of them. The formula reproduces the boxed answer on 0.549 of them; plain-number formulas (uncheckable): 0.071.

Why the other first attempts could not be checked: formula keeps symbols without a value 27, formula code indented (IndentationError) 19, plan value not a number 11, no readable JSON plan 9, formula program failed 6, other tool error 2. No boxed answer: 17.

First reply identical to P's on 256 problems; final answer differs from P's on 9.

| detector | fires on | precision | recall | lift |
|---|---|---|---|---|
| dimension check | 0.418 (76) | 0.855 | 0.481 | 1.15 |
| limit check | 0.703 (128) | 0.781 | 0.741 | 1.05 |
| either check | 0.819 (149) | 0.779 | 0.859 | 1.05 |
| formula mismatch | 0.451 (82) | 0.866 | 0.526 | 1.17 |
| any signal | 0.852 (155) | 0.768 | 0.881 | 1.04 |

Base error rate of those answers: 0.742 (a useful detector has precision above it).

Revised 159 problems: repaired (wrong->right) 1, harmed (right->wrong) 0. A revision changed the numerical answer on 18 of them; on 1 a later attempt had the right answer when the first did not.
146 of 297 revision replies repeated the previous reply character for character.
Abstaining on flagged answers: coverage 0.457, accuracy on answered 0.359 (vs 0.273 answering all).

## P-D: checks as error detectors (first attempt)

First-attempt accuracy 0.270. The first attempt produced a usable answer and a formula that ran on 0.711 of problems. Statistics below use those 182 answers; the limit check could not evaluate at least one case on 0.066 of them. The formula reproduces the boxed answer on 0.549 of them; plain-number formulas (uncheckable): 0.071.

Why the other first attempts could not be checked: formula keeps symbols without a value 27, formula code indented (IndentationError) 19, plan value not a number 11, no readable JSON plan 9, formula program failed 6, other tool error 2. No boxed answer: 17.

First reply identical to P's on 256 problems; final answer differs from P's on 7.

| detector | fires on | precision | recall | lift |
|---|---|---|---|---|
| dimension check | 0.418 (76) | 0.855 | 0.481 | 1.15 |
| limit check | 0.626 (114) | 0.789 | 0.667 | 1.06 |
| either check | 0.775 (141) | 0.787 | 0.822 | 1.06 |
| formula mismatch | 0.451 (82) | 0.866 | 0.526 | 1.17 |
| any signal | 0.824 (150) | 0.773 | 0.859 | 1.04 |

Base error rate of those answers: 0.742 (a useful detector has precision above it).

Revised 187 problems: repaired (wrong->right) 1, harmed (right->wrong) 1. A revision changed the numerical answer on 20 of them; on 1 a later attempt had the right answer when the first did not.
174 of 369 revision replies repeated the previous reply character for character.
Abstaining on flagged answers: coverage 0.297, accuracy on answered 0.421 (vs 0.270 answering all).

## P-L: checks as error detectors (first attempt)

First-attempt accuracy 0.270. The first attempt produced a usable answer and a formula that ran on 0.711 of problems. Statistics below use those 182 answers; the limit check could not evaluate at least one case on 0.077 of them. The formula reproduces the boxed answer on 0.549 of them; plain-number formulas (uncheckable): 0.071.

Why the other first attempts could not be checked: formula keeps symbols without a value 27, formula code indented (IndentationError) 19, plan value not a number 11, no readable JSON plan 9, formula program failed 6, other tool error 2. No boxed answer: 17.

First reply identical to P's on 256 problems; final answer differs from P's on 4.

| detector | fires on | precision | recall | lift |
|---|---|---|---|---|
| dimension check | 0.418 (76) | 0.855 | 0.481 | 1.15 |
| limit check | 0.703 (128) | 0.781 | 0.741 | 1.05 |
| either check | 0.819 (149) | 0.779 | 0.859 | 1.05 |
| formula mismatch | 0.451 (82) | 0.866 | 0.526 | 1.17 |
| any signal | 0.852 (155) | 0.768 | 0.881 | 1.04 |

Base error rate of those answers: 0.742 (a useful detector has precision above it).

Revised 221 problems: repaired (wrong->right) 1, harmed (right->wrong) 0. A revision changed the numerical answer on 14 of them; on 1 a later attempt had the right answer when the first did not.
220 of 438 revision replies repeated the previous reply character for character.
Abstaining on flagged answers: coverage 0.160, accuracy on answered 0.366 (vs 0.273 answering all).

## P: checks as error detectors (first attempt)

First-attempt accuracy 0.270. The first attempt produced a usable answer and a formula that ran on 0.711 of problems. Statistics below use those 182 answers; the limit check could not evaluate at least one case on 0.066 of them. The formula reproduces the boxed answer on 0.549 of them; plain-number formulas (uncheckable): 0.071.

Why the other first attempts could not be checked: formula keeps symbols without a value 27, formula code indented (IndentationError) 19, plan value not a number 11, no readable JSON plan 9, formula program failed 6, other tool error 2. No boxed answer: 17.

| detector | fires on | precision | recall | lift |
|---|---|---|---|---|
| dimension check | 0.418 (76) | 0.855 | 0.481 | 1.15 |
| limit check | 0.626 (114) | 0.789 | 0.667 | 1.06 |
| either check | 0.775 (141) | 0.787 | 0.822 | 1.06 |
| formula mismatch | 0.451 (82) | 0.866 | 0.526 | 1.17 |
| any signal | 0.824 (150) | 0.773 | 0.859 | 1.04 |

Base error rate of those answers: 0.742 (a useful detector has precision above it).

Revised 224 problems: repaired (wrong->right) 1, harmed (right->wrong) 1. A revision changed the numerical answer on 20 of them; on 1 a later attempt had the right answer when the first did not.
220 of 444 revision replies repeated the previous reply character for character.
Abstaining on flagged answers: coverage 0.145, accuracy on answered 0.405 (vs 0.270 answering all).
