PRIVACY MIRROR {version} FOR WINDOWS 11 (x64)

START
1. Extract the whole ZIP file into a folder of your choice. Do not start it from inside the ZIP.
2. Double-click "Start Privacy Mirror.cmd".
3. Your browser opens http://127.0.0.1:8765. The first start can take 10 to 20 seconds.

Nothing to install: no Python, no Node.js, no administrator right. The folder can be moved.

STOP
Settings > Stop Privacy Mirror > Quit. Closing the tab is not enough: the local engine then stops by itself
after one hour.

OPTIONAL PARTS (Settings > Optional parts)
Each one is downloaded only if you press its button.
- Name recognition, 136 MB, from huggingface.co. Needed to find names that have no label. Without it, results are
  incomplete and the application says so.
- Video tools (FFmpeg), 119 MB, from github.com. Needed for videos only.
Everything else works at once and offline. A local language model through Ollama is optional too.

IF WINDOWS SHOWS A WARNING
Privacy Mirror is free and its start file has no paid publisher signature. Windows can therefore show a warning, or
refuse to open it.
- Download only from the GitHub Releases page of the project, and compare the SHA-256 of the ZIP file with
  SHA256SUMS.txt:   certutil -hashfile PrivacyMirror-{version}-Windows-x64.zip SHA256
- "Windows protected your PC" or "The publisher could not be verified": decide after that check.
- Smart App Control can block the start file without offering a choice. Do not switch this protection off for
  Privacy Mirror: use the browser edition, or run the project from its source code.

YOUR DATA
Models, policies, counters and the technical log are in %LOCALAPPDATA%\PrivacyMirror. Pictures and texts are never
saved. Videos need a temporary folder that is deleted afterwards.

REMOVE
Quit the application, delete the extracted folder, then delete %LOCALAPPDATA%\PrivacyMirror.

LIMITS
No detector finds everything. Look at the result before you share it. This package was tested on one Windows 11
computer. Windows 10, Windows on ARM and older versions were not tested.

Licence: Apache-2.0. Other components: THIRD_PARTY_NOTICES.md, the licences folder, and packages\*.dist-info.
