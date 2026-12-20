# When to answer: checks vs. a vote (test, 256 problems)

| rule | answered (coverage) | accuracy on answered | 95% CI | correct answers / all problems |
|---|---|---|---|---|
| P: every check passed | 37/256 (14.5%) | 15/37 = 40.5% | 26.3%–56.5% | 5.9% |
| B1: ≥5 of 8 samples agree | 97/256 (37.9%) | 57/97 = 58.8% | 48.8%–68.0% | 22.3% |

Vote threshold curve (B1):

| m (samples that agree) | answered | accuracy on answered | 95% CI |
|---|---|---|---|
| ≥1 | 256 (100.0%) | 36.3% | 30.7%–42.4% |
| ≥2 | 223 (87.1%) | 41.3% | 35.0%–47.8% |
| ≥3 | 182 (71.1%) | 45.6% | 38.5%–52.9% |
| ≥4 | 135 (52.7%) | 51.9% | 43.5%–60.1% |
| ≥5 | 97 (37.9%) | 58.8% | 48.8%–68.0% |
| ≥6 | 73 (28.5%) | 68.5% | 57.1%–78.0% |
| ≥7 | 55 (21.5%) | 74.5% | 61.7%–84.2% |
| ≥8 | 38 (14.8%) | 78.9% | 63.7%–88.9% |

Same coverage as the checks rule (37 problems): the vote rule keeps the 0 problems with more than 8 agreeing samples plus 37 of the 38 with exactly 8 (ties broken at random): expected accuracy 78.9%.

On the 37 problems where every check passed: B1's majority answer is right on 20, P's on 15; 26 of them also have ≥5 agreeing samples.
