# Implementation status

Version 0.1.0, 2026-12-16. Public Beta. Last audit: [../FINAL_AUDIT.md](../FINAL_AUDIT.md).

## State of the features

| Feature | State | Limits |
|---|---|---|
| Smart Screenshot | Working | See the benchmark for what is missed |
| AI Firewall | Working | Plain text and pictures only |
| Video Protection | Working | 3.6 frames per second when the picture keeps changing. The detectors read 10 exported frames again, not all. No sound analysis. A secret typed without a label is masked only once its format is recognised |
| Live Shield | Experimental | 1.3 s for a new scene (median), 2.5 s at worst on the test pictures. Tried with a tab capture in Edge, not with Teams, Zoom, Meet or OBS |
| Policies, analytics, settings, status | Working | |
| Local LLM | Optional, working | Tested with qwen2.5:7b only. Not used for videos and live |
| Languages | Partial | French, German and Arabic cover the main journey. They were not reviewed by native speakers |
| Privacy Mirror Web | Published, beta | Screenshots only. Finds less than the desktop edition. Tested with Edge and Chrome |
| Windows package | Published, beta | Unsigned: refused by Smart App Control. Not tested on a clean computer |
| Static demo | Published with the website | Replays recorded results |
| CI | Runs on GitHub at each push | Linux runner. This does not make Linux a supported platform |
| Linux, macOS | Scripts written, **not tested** | |

## Last complete check, on Windows 11 with Edge

| Suite | Run | Passed | Failed | Skipped |
|---|---|---|---|---|
| Backend, real models and real LLM included (`pytest`) | 186 | 186 | 0 | 0 |
| Interface logic (Vitest) | 16 | 16 | 0 | 0 |
| Browser, real backend (Playwright) | 23 | 23 | 0 | 0 |

Backend line coverage: 95 %. Ruff, ESLint and TypeScript: no finding. `npm audit` and `pip-audit`: no known vulnerability on that date.
Before the audit, a clean copy of the project was installed with `setup.ps1`, checked with `test.ps1 -Fast` without the optional models (5 tests skipped, as intended) and started.

## Benchmark, `test` split, default mode

Precision 98.4 %, recall 92.7 %, F1 95.5 %, credentials fully hidden 100 % (44 of 44), median 1.51 s.
On 14 new web pages never used for tuning: precision 100 %, recall 92.5 % (3 names missed of 40 values). Weak points: BIC (0 of 4), identity numbers
(4 of 8), names (83 %). Full report: [../benchmarks/BENCHMARK_REPORT.md](../benchmarks/BENCHMARK_REPORT.md).

The Python detectors were not changed after this measurement. Web edition: precision 97.4 %, recall 86.6 %, 42 of 44 credentials.
Deployment tests: [DEPLOYMENT_REPORT.md](DEPLOYMENT_REPORT.md).

## Resume the work

1. Read `CLAUDE.md`, then [../ROADMAP.md](../ROADMAP.md).
2. `scripts\setup.ps1`, `scripts\test.ps1 -Browser msedge`.
3. First publication: [PUBLISHING.md](PUBLISHING.md).
