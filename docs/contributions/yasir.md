# Contribution Statement

- Name: Yasir Zafar
- Roll number: 23L-3029
- GitHub: [@Yasir-Zafar](https://github.com/Yasir-Zafar)

## What I worked on

- **Project setup.** Set up the repository, the Nix flake dev shell with direnv, the Python package scaffold, GitHub Actions CI (ruff and pytest on Python 3.11 and 3.12), and the PR and issue templates. Managed the Trello board and reviewed and merged the team's PRs.
- **Design spec.** Wrote the design: the zero-width alphabet, the 116-bit payload, the key hierarchy, where frames go in the text, and the five trace outcomes.
- **Zero-width codec.** `zw.py` turns bits into zero-width characters and back, and can strip or reveal them.
- **Keys and tags.** `crypto.py` makes and loads the master key, derives a key per document, and makes and checks the truncated HMAC-SHA256 tags with `hmac.compare_digest`. It is tested against the RFC 4231 test vectors.
- **Frame format.** `payload.py` packs and unpacks the payload, builds frames and finds whole and damaged frames in text.
- **Tracing.** `trace.py` checks every frame on its own and decides the outcome. Only a frame with a valid tag can name a recipient.
- **Forgery experiment.** `eval/forgery.py` tried 1,000,000 random tags, 2,450 recipient-ID swaps and 5,800 bit flips. None named the wrong person.
- **Documentation.** Wrote the architecture document, the final report and the presentation.

## Pull requests

- [#1](https://github.com/Yasir-Zafar/InkTrace/pull/1), [#2](https://github.com/Yasir-Zafar/InkTrace/pull/2), [#3](https://github.com/Yasir-Zafar/InkTrace/pull/3), [#4](https://github.com/Yasir-Zafar/InkTrace/pull/4), [#6](https://github.com/Yasir-Zafar/InkTrace/pull/6), [#7](https://github.com/Yasir-Zafar/InkTrace/pull/7): repo setup, dev shell, templates, doc skeletons, Python scaffold, CI
- [#5](https://github.com/Yasir-Zafar/InkTrace/pull/5): design spec
- [#8](https://github.com/Yasir-Zafar/InkTrace/pull/8): zero-width codec
- [#9](https://github.com/Yasir-Zafar/InkTrace/pull/9): keys and HMAC tags
- [#11](https://github.com/Yasir-Zafar/InkTrace/pull/11): payload and frames
- [#12](https://github.com/Yasir-Zafar/InkTrace/pull/12): tracing
- [#13](https://github.com/Yasir-Zafar/InkTrace/pull/13): forgery experiment
- [#10](https://github.com/Yasir-Zafar/InkTrace/pull/10), [#14](https://github.com/Yasir-Zafar/InkTrace/pull/14): docs layout and architecture document
- [#22](https://github.com/Yasir-Zafar/InkTrace/pull/22): presentation, talk script and live demo
