**Public Beta**, first public version. Privacy Mirror finds keys, accounts and personal data in a screenshot, masks them, and checks the exported file again.

**Nothing to install?** Use [Privacy Mirror Web](https://mrrjab.github.io/privacy-mirror/app/). It runs in your browser, for screenshots only, and finds less than this application: no faces, no QR codes, fewer names (86.6 % of the values found on our test pictures, against 92.7 %).

## Install on Windows 11 (x64)

1. Download `PrivacyMirror-0.1.0-Windows-x64.zip` and compare its SHA-256 with `SHA256SUMS.txt`:
   `certutil -hashfile PrivacyMirror-0.1.0-Windows-x64.zip SHA256`
2. Extract the whole ZIP file, then double-click `Start Privacy Mirror.cmd`. Your browser opens the application.
3. In Settings, add name recognition (136 MB, huggingface.co) and video tools (FFmpeg, 119 MB, github.com) if you need them. Nothing is downloaded without your click.

No administrator right, no Python and no Node.js are needed. To stop the application: Settings > Quit.

## Windows warnings

The start file has no publisher signature.

- **With Smart App Control on, Windows 11 refuses to open it.** We tested this. Do not turn the protection off for Privacy Mirror: use the web edition, or run the project from its source code.
- Without Smart App Control, Windows can show a security warning. Check the SHA-256 before you decide.

## Known limits

- No detector finds everything. Look at the result before you share it.
- Tested on one Windows 11 computer. A test on a fresh Windows installation is still missing. Windows 10, Windows on ARM, Linux and macOS were not tested.
- Video Protection is slow (3.6 frames per second when the picture keeps changing). Live Shield is experimental.
- The measured results come from invented pictures. Expect lower results on real screenshots.
