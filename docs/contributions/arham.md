# Contribution Statement

- Name: Arham Basit
- Roll number: 23L-3016
- GitHub: [@Arham-codes](https://github.com/Arham-codes)

## What I worked on

- **Embedding.** `embed.py` picks safe gaps in the text and puts whole frames in the first gap, the last gap and every 40th gap in between, so a partial copy still carries a frame.
- **Storage.** `store.py` keeps documents, recipients, issued copies and a trace log in SQLite. The key is never stored.
- **Command line tool.** `cli.py` has `keygen`, `doc add`, `recipients add`, `embed`, `trace`, `inspect`, `strip` and `web`, with exit codes for each trace outcome.
- **Web demo.** A Flask app with Embed and Trace pages, a copy button that keeps the hidden characters, a hidden-character view, size limits and CSRF-protected forms. It only listens on localhost.
- **Demo data.** A 501-word fictional memo and five fake recipients, plus `scripts/demo.sh`.
- **Attack experiments.** Repeatable attacks on our own scheme: stripping, Unicode normalization, whitespace collapse, partial copies, random deletion, retyping, paragraph shuffling, HTML round trip, bit flips, recipient-ID swaps, random frames and merged copies. Results are in `eval/results/attacks.csv`.
- **Partial-leak study.** Measured how often a random piece of the text still traces for each repeat interval. At the default interval, a 40-word piece traced at least 95% of the time.
- **Security analysis.** Wrote the threat model, security goals, non-goals, forgery discussion, limitations, ethics and improvements.

## Pull requests

- [#15](https://github.com/Yasir-Zafar/InkTrace/pull/15): embedding, SQLite store, CLI, web demo, demo data, attack experiments, partial-leak study and security analysis
