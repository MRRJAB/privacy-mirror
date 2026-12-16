# LinkedIn post

Picture: `docs/assets/banner-linkedin.png`, or the video described in `DEMO_SCRIPT.md`.

---

Your screenshot knows more about you than you think.

Developers accidentally expose API keys.
Companies accidentally share confidential information.
People accidentally reveal their personal data.

So I built Privacy Mirror: an AI-powered privacy firewall that detects and masks sensitive information before you share it.

→ Screenshots: keys, accounts, names, faces and QR codes are found, masked and checked again in the exported file
→ AI prompts: values become placeholders before you paste them into a chatbot
→ Recordings: every frame is checked
→ Live screen protection: experimental, and labelled as such

Local-first AI. Open source. Zero paid APIs.

What I measured, on 68 synthetic screenshots with 261 sensitive values, on a laptop processor:
• 92.7 % of the values found, 98.4 % precision
• rules alone found 48.3 %: context and a small name model made the difference
• 1.5 seconds per screenshot (median)

And what I learned: it is not perfect, and it says so. Real screenshots are messier than synthetic ones. Always look before you share.

Code, method and limits: [repository link]
Try it in your browser, your picture stays on your device: [website link]

What was the worst thing you ever saw in a shared screenshot?

#privacy #cybersecurity #opensource #AI

---

## Before posting

- Replace both links. Put them in the first comment if you prefer.
- Do not add "100 % secure", "GDPR compliant" or any number that is not in `benchmarks/BENCHMARK_REPORT.md`.
- If the detectors changed, run the benchmark again and update the three numbers.
