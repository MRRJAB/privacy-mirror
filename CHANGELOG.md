# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow [Semantic Versioning](https://semver.org/).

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
