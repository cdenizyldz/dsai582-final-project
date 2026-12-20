# When to answer: checks vs. a vote (dev, 64 problems)

| rule | answered (coverage) | accuracy on answered | 95% CI | correct answers / all problems |
|---|---|---|---|---|
| P: every check passed | 10/64 (15.6%) | 3/10 = 30.0% | 10.8%–60.3% | 4.7% |
| B1: ≥5 of 8 samples agree | 25/64 (39.1%) | 14/25 = 56.0% | 37.1%–73.3% | 21.9% |

Vote threshold curve (B1):

| m (samples that agree) | answered | accuracy on answered | 95% CI |
|---|---|---|---|
| ≥1 | 64 (100.0%) | 34.4% | 23.9%–46.6% |
| ≥2 | 54 (84.4%) | 40.7% | 28.7%–54.0% |
| ≥3 | 41 (64.1%) | 46.3% | 32.1%–61.3% |
| ≥4 | 36 (56.2%) | 47.2% | 32.0%–63.0% |
| ≥5 | 25 (39.1%) | 56.0% | 37.1%–73.3% |
| ≥6 | 24 (37.5%) | 58.3% | 38.8%–75.5% |
| ≥7 | 18 (28.1%) | 66.7% | 43.7%–83.7% |
| ≥8 | 11 (17.2%) | 63.6% | 35.4%–84.8% |

Same coverage as the checks rule (10 problems): the vote rule keeps the 0 problems with more than 8 agreeing samples plus 10 of the 11 with exactly 8 (ties broken at random): expected accuracy 63.6%.

On the 10 problems where every check passed: B1's majority answer is right on 5, P's on 3; 5 of them also have ≥5 agreeing samples.
