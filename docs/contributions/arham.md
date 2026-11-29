# Contribution Statement

- Name: Arham Basit
- Roll number: 23L-3016
- GitHub: [@Arham-codes](https://github.com/Arham-codes)

## What I worked on

- **C21 - web demo foundation.** Built the Flask application factory, Embed and Trace pages, a
  copy-to-clipboard flow that retains zero-width characters, a hidden-character view, size limits,
  CSRF-protected POST forms, and a typed backend boundary for the pending store/embedder wiring.
  Added Flask test-client coverage for the routes, CSRF, escaping, paste limits, and copying.
- **C22 - demo data.** Added a 501-word fictional internal memo and five fake recipients using
  reserved `.example.test` contact addresses. The executable demo script remains pending the CLI.
- **C30 - attack harness foundation.** Added reproducible text transformations and frame-level
  forgery attacks, with tests covering stripping, normalization, partial copying, HTML round trips,
  bit edits, identifier changes, transplants, random frames, and collusion.
- **C42 - security analysis.** Wrote the threat model, security goals, non-goals, evidence-linked
  forgery discussion, limitations, ethics considerations, and improvement paths. I also added the
  HMAC test-vector, Unicode, and fingerprint-code references.

The remaining assigned work depends on the production embedder, SQLite store, and CLI. I will add
the web-service adapter, attack CSV runner, manual platform evidence, partial-leak curve, and demo
rehearsal material once those components are available.

## Pull requests

- C21: `feat/web` - local commit `da5e9b9` (PR to be opened after store/embedder/CLI integration)
- C22: `chore/demo-data` - local commit `a00d93e` (PR to be opened)
- C30: `test/attack-harness` - local commit `e1bb423` (PR to be opened after the results runner)
- C42: `docs/security-analysis` - local commit `c1d7210` (PR to be opened)
