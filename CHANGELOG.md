# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-17

Detection was rebuilt after a screenshot of a Notepad window, with two labelled passwords and an API key, gave no finding.

### Added

- One list of 56 entity types with their labels in English, French, German and Arabic, used by both editions. See [docs/DETECTION.md](docs/DETECTION.md).
- Search of the value beside a label, under it, or in its column. Checks for Tunisian, French and German formats.
- Arabic text recognition. Weaker than the other languages, and announced as partial in the web edition.
- French and German text recognition in the web edition.
- Detection options: language, countries, your own words, labels and identifier formats. The last three can be saved in a policy.
- Messages when no text was read, when the text was hard to read, when an alphabet is not supported, or when the analysis is incomplete.
- A panel that shows the text that was read, on request.
- A second evaluation set: 324 pictures in four languages.

### Changed

- A score of 0 is neutral instead of green, and says that it is not a guarantee.
- Each finding says if it comes from a known format, a label, a model or your own rule.
- The web edition loads more: about 10 MB, and up to 6 MB more for Arabic, only when it is needed.

### Fixed

- A key or token made of letters only was ignored, even next to its label.
- A label and its value were separated when text recognition lost the colon.
- The Windows package contained the Arabic model but did not use it. Corrected before the release.

## [0.1.0] - 2026-12-16

First version, Public Beta.

### Added

- Smart Screenshot: detection, mask editor, protected export, verification of the exported file.
- AI Firewall: stable placeholders, text and picture import, copy and export.
- Video Protection: every frame checked, tracking, protected MP4, verification of every exported frame.
- Live Shield (experimental): protected copy of a shared window, covered on any doubt.
- Six built-in policies and custom policies with keywords, internal domains and priorities.
- Optional second opinion from a local Ollama model.
- Synthetic dataset, benchmark and report.
- Interface in English, with French, German and Arabic for the main journey, dark and light themes.
- Static demo that replays recorded results.
- Privacy Mirror Web: the screenshot studio in the browser, without any server, and a website.
- Windows package that needs no installation, with optional parts added from the settings page.

### Fixed before the first publication

Twenty-two defects found by the final audit, listed in [FINAL_AUDIT.md](FINAL_AUDIT.md). The most important: a race that could leave a name in the
protected text, videos kept on disk after their time limit, a score of 0 with a mask placed elsewhere, masks that started too late in fixed-width fonts.
