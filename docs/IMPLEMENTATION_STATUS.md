# Implementation status

Version 0.2.0, 2026-12-17. The website, the web edition and the Windows package are published in this version. Last audit, of version 0.1.0: [../FINAL_AUDIT.md](../FINAL_AUDIT.md).

## State of the features

| Feature | State | Limits |
|---|---|---|
| Smart Screenshot | Working | See the benchmark for what is missed |
| AI Firewall | Working | Plain text and pictures only |
| Video Protection | Working | 2.9 frames per second when the picture keeps changing. The detectors read 10 exported frames again, not all. No sound analysis. A secret typed without a label is masked only once its format is recognised |
| Live Shield | Experimental | 1.5 s for a new scene (median), 2.6 s at worst on the test pictures. Tried with a tab capture in Edge, not with Teams, Zoom, Meet or OBS |
| Labelled data in English, French, German | Working | List by category: [DETECTION.md](DETECTION.md) |
| Arabic text | Working on desktop, partial on the web | Weaker than the other languages. Tested with standard fonts drawn by Edge |
| Policies, analytics, settings, status | Working | |
| Local LLM | Optional, working | Tested with qwen2.5:7b only. Not used for videos and live |
| Languages of the interface | Partial | French, German and Arabic cover the main journey. They were not reviewed by native speakers |
| Privacy Mirror Web | Published, beta | Screenshots only. Finds less than the desktop edition. Tested with Edge and Chrome |
| Windows package | Published, beta | Unsigned: refused by Smart App Control. Not tested on a clean computer |
| Static demo | Published with the website | Replays recorded results |
| CI | Runs on GitHub at each push | Linux runner. This does not make Linux a supported platform |
| Linux, macOS | Scripts written, **not tested** | |

## Last complete check, on Windows 11 with Edge

| Suite | Run | Passed | Failed | Skipped |
|---|---|---|---|---|
| Backend, real models and real LLM included (`pytest`) | 361 | 361 | 0 | 0 |
| Interface logic (Vitest) | 198 | 198 | 0 | 0 |
| Browser, real backend (Playwright) | 25 | 25 | 0 | 0 |
| Website and web edition, production files (Playwright) | 10 | 10 | 0 | 0 |

Ruff, ESLint and TypeScript: no finding. `npm audit` and `pip-audit`: no known vulnerability on that date.
The Windows package of version 0.2.0 was started with its own Python on this computer, with an empty profile, and found the values of five test pictures in four languages. This check found that the Arabic model of the package was never used: only the launcher was corrected, the rest of the package is unchanged. A test now covers it.
For version 0.1.0, a clean copy of the project was installed with `setup.ps1`, checked with `test.ps1 -Fast` without the optional models (5 tests skipped, as intended) and started.

## Benchmark, version 0.2.0

| Set | Edition | Precision | Recall | Credentials found |
|---|---|---|---|---|
| `test`, 68 pictures | Desktop | 97.3 % | 96.2 % | 44 of 44 |
| `test`, 68 pictures | Web | 96.4 % | 92.3 % | 42 of 44 |
| `final`, 120 screens in four languages | Desktop | 99.7 % | 94.1 % | 90 of 96 |
| `final`, 120 screens in four languages | Web | 99.2 % | 93.4 % | 84 of 96 |

Weak points on `final`: phone numbers (21 of 28 on desktop), passwords (54 of 60 on desktop, 51 of 60 on the web), Arabic (88.5 %).
On `test`: names (85 %). Full report: [../benchmarks/BENCHMARK_REPORT.md](../benchmarks/BENCHMARK_REPORT.md).

Deployment tests: [DEPLOYMENT_REPORT.md](DEPLOYMENT_REPORT.md).

## Resume the work

1. Read `CLAUDE.md`, then [../ROADMAP.md](../ROADMAP.md).
2. `scripts\setup.ps1`, `scripts\test.ps1 -Browser msedge`.
3. Publication: [PUBLISHING.md](PUBLISHING.md), after the approval of the maintainer. The misses of the set `final` were never read: keep it so, or write a new set.
