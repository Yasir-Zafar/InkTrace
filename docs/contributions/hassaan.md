# Contribution Statement

- Name: Muhammad Hassaan Moazan
- Roll number: 23L-3003
- GitHub: [@MHM0321](https://github.com/MHM0321)

## What I worked on

- **Web demo fix (C20/C21).** Found that `inktrace web` returned a server error for every request that read the database: one SQLite connection was shared across Flask's request threads. The web adapter now opens a short-lived store for each request. Added a threaded regression test and a `Store.document_text` lookup, and kept demo keys (`*.hex`, `.demo/`) out of git.
- **Embedder corpus and placement fix (C14).** Built a fixture corpus of six varied texts: English, mixed Urdu/English, an emoji chat with a ZWJ emoji, code with tabs, URLs and numbers, and a short note. Each is also tested with CRLF line endings. The invariant tests run over this corpus. They exposed an off-by-one in gap selection that let frames follow emoji or Urdu text; fixing it made the code match the placement spec.
- **CLI tests (C20).** Tests for every `trace` exit code, CSV import, `inspect`, `strip`, trace logging, error paths and the localhost-only web bind. CLI coverage went from 72% to 100%, and overall coverage from 89% to 96%.
- **Performance benchmarks (C33).** `eval/bench.py` measures embed and trace time from 1 KB to 1 MB and the size overhead of frames for each repeat interval, with CSV, plot and summary. The results went into the security analysis: speed is linear and not a constraint, but frames add about 150% to the memo's UTF-8 size.
- **README and run instructions (C40).** Rewrote the README with setup (Nix, venv, Windows), a CLI walkthrough, the exit codes, the web demo, the experiments and the results. Added `python -m inktrace` so the CLI and `scripts/demo.sh` work inside the Nix dev shell.
- **Platform tests (C32).** Ran the WhatsApp Web, Gmail, Google Docs and Word tests and wrote `eval/platform_check.py`, which builds a test kit and traces the returned text. Recorded the results with the raw evidence. Gmail and Word strip U+200B, which breaks every frame. Added this finding and an alphabet improvement to the security analysis.

## Pull requests

- [#16](https://github.com/Yasir-Zafar/InkTrace/pull/16): web demo crashed on every database request
- [#17](https://github.com/Yasir-Zafar/InkTrace/pull/17): ASCII on both sides of a gap; fixture corpus and CLI tests (C14, C20)
- [#18](https://github.com/Yasir-Zafar/InkTrace/pull/18): performance benchmarks and size overhead (C33)
- [#19](https://github.com/Yasir-Zafar/InkTrace/pull/19): README and run instructions (C40)
- [#20](https://github.com/Yasir-Zafar/InkTrace/pull/20): WhatsApp, Gmail, Docs and Word platform results (C32)
