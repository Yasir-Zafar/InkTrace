# Platform Test Results

One row per channel. Each channel was tested with its own recipient's copy of the demo memo (full copy, 13 frames) and with one 77-word paragraph of it (partial copy, 2 frames). The text was copied from a UTF-8 file, pasted into the app, copied back out of it and saved, then traced. Per-file numbers are in [eval/results/platforms.csv](../../eval/results/platforms.csv); the exact text sent and returned is in [evidence/2026-11-29/](evidence/2026-11-29/).

All tests ran on Windows 10 Pro 22H2 (build 19045.6466).

| Channel | App / version | Full copy | Partial copy | Valid frames kept | Notes | Tested by | Date |
|---|---|---|---|---|---|---|---|
| WhatsApp | WhatsApp Web, Edge 158.0.4370.45 | traced (Amina Rahman) | traced (Amina Rahman) | 13/13, 2/2 | Sent to "Message yourself", copied from the received message. All hidden characters kept. | Hassaan | 2026-11-29 |
| Gmail | Gmail web, default compose, Edge 158.0.4370.45 | tampered, nobody named | tampered, nobody named | 0/13, 0/2 | Emailed to self, copied from the received email. Every U+200B was removed while U+200C and U+2060 were kept, so every frame was damaged. | Hassaan | 2026-11-29 |
| Google Docs | Google Docs web, Edge 158.0.4370.45 | traced (Chen Wei) | traced (Chen Wei) | 13/13, 2/2 | Pasted into a new document, copied back out. All hidden characters kept. | Hassaan | 2026-11-29 |
| Microsoft Word | Word for Microsoft 365, 16.0.20326.20318 | tampered, nobody named | tampered, nobody named | 0/13, 0/2 | Pasted, saved as .docx, reopened, copied out. Every U+200B removed, as in Gmail. | Hassaan | 2026-11-29 |
| Retyped by hand | n/a | not tested by hand | | | Expected to fail. The automated `retype` attack gives `not_found` ([attacks.csv](../../eval/results/attacks.csv)). | | |
| Strip script | n/a | not_found | | 0 | `inktrace strip` and the `strip_all_zw` attack remove every frame ([attacks.csv](../../eval/results/attacks.csv)). | automated | 2026-11-29 |

In every test the visible text came back unchanged apart from line endings (the Windows clipboard returns CRLF).

## What this shows

- **Two of four channels keep the watermark.** WhatsApp Web and Google Docs passed every hidden character through, and both full and partial copies traced to the right recipient.
- **Gmail and Word remove U+200B (ZERO WIDTH SPACE) only.** They keep U+200C (ZERO WIDTH NON-JOINER) and U+2060 (WORD JOINER). InkTrace writes 0-bits as U+200B, so losing them corrupts every frame. Nothing is left to trace, even though most of the hidden characters survived.
- **The failure is safe.** No damaged frame named anyone; the outcome was `tampered`. Here, though, `tampered` was caused by the app and not by an attacker, so a `tampered` result should be read as "damaged or tampered", not as proof of bad intent.

These results describe the exact paths tested on that date. Other versions, the mobile apps, or Gmail's plain-text mode may behave differently.

## Repeating or extending the tests

```sh
python -m eval.platform_check make --kit .platform-test     # key, database and copies
# Paste each file in .platform-test/send/ through its app, copy the result back out and
# save it in the matching file in .platform-test/returned/. Then:
python -m eval.platform_check check --kit .platform-test --out eval/results/platforms.csv
```

To test other apps, pass `--channels telegram slack ...` to `make`. Keep the kit out of git: it contains a key.
