# Threat model

## What is protected

The content of the files and texts that a user checks, the values found in them, and the exported copy.

## Boundaries

| Zone | Trust |
|---|---|
| The user's account on the computer | Trusted. A program running under it can already read the screen and the files |
| The page served by the local engine | Trusted, isolated by its own origin and a strict content security policy |
| Other websites open in the browser | Hostile |
| Analysed files, and the text inside them | Hostile |
| Local language model | Not trusted for decisions. It only suggests |
| Ollama server | Trusted on loopback only |
| Package and model sources | Trusted at installation, then pinned by hash |

## Threats and answers

| Threat | Answer | What remains |
|---|---|---|
| A website calls the local engine, or uses DNS rebinding | `Host` and `Origin` allow-lists, no CORS, session token, same checks on the WebSocket | A browser extension with access to every page |
| Another device on the network connects | Listens on `127.0.0.1` | A user who changes `PM_HOST` |
| Malformed or huge picture or video | Content check, limits on size, pixels, duration and time, decoding in maintained libraries | An unknown flaw in a decoder |
| Crafted text that makes a pattern very slow | Bounded and possessive quantifiers, tested on hostile input | New patterns: the test must be extended |
| File name or identifier used to reach another file, or to add an option to FFmpeg | Names given by the user are never used as paths. Videos get a random folder and fixed names. FFmpeg receives a list of arguments, without a shell, and local protocols only | |
| Script hidden in a text, a file name or a policy, shown by the interface | React writes text, never HTML. The content security policy refuses inline and remote scripts | A flaw in the browser |
| Masking interrupted by a cancel, an error or a stop | A video can be downloaded only after its export is complete and checked. Partial files are deleted | Files of a killed process stay until the next start |
| Instructions hidden in a picture, aimed at the LLM | Text is passed as data, the answer follows a schema, values must exist in the document, findings are only added | The model may miss what rules did not cover either |
| Masked content recovered from the export | Pixels overwritten, file encoded from the pixel array, no metadata, exported file analysed again (all frames for the masks, 10 frames read again by the detectors for a video) | Blur and pixelation, announced as weak. The length of a mask hints at the length of the value |
| The text that was read is kept or sent | It is not part of the report. It is given only when the user opens the panel, and never stored | It is visible on the screen while the panel is open |
| Secret written in a log, an error or the database | Values are absent from messages, log filter, access log off, tests that search for the values | A crash report made by the operating system |
| Temporary video left on the disk | Deleted on close, closed tab, cancel, failure, after 30 minutes, start-up and shutdown | If the process is killed, the files stay until the next start. Deleted data can sometimes be recovered from a disk. Use disk encryption |
| Original frame shown by Live Shield | Only server answers are drawn, covered by default and on any failure or delay | A value that the detectors miss |
| Partially typed secret in a recording | Labels are enough to mask from the first characters | Without a label, the first characters stay visible until the format is recognised |
| Misplaced trust in the result | Score of 0 explained and neutral in colour, text that could not be read is announced, detectors that failed reduce the confidence shown, limits stated in the application | The user shares without looking |
| Web edition: a script sends the picture away | Every file comes from the site, `connect-src 'self'` in the page and its workers, no storage of content, tested offline | GitHub Pages cannot send security headers. Whoever controls the repository controls the page. Browser extensions |
| Optional part replaced during its download | HTTPS, fixed address, SHA-256 checked before the file is used | |
| Modified Windows package | SHA-256 next to the download | The start file has no publisher signature |
| Compromised dependency | Lock files with hashes, audits in CI | A malicious version published before it is known |
