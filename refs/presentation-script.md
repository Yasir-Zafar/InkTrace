# Talk script

Slides ~3.5 min, demo ~3 min.

## Yasir

- Slide 1: "We are group 9. InkTrace finds who leaked a text."
- Slide 2: "A memo goes to five people. One leaks it. Encryption can't help, they could all read it."
- Slide 3: "Each copy gets a hidden code: who and which document. Signed with HMAC. Made of invisible characters, so copies look the same."

## Arham

- Slide 4: "We hide the code between words, every 40 words. Tracing checks the signature. Bad signature, nobody is blamed."
- Slide 5: "A million forged codes, zero wrong names. Partial copies still trace. Stripping or retyping removes it."

## Hassaan

- Slide 6: "WhatsApp and Google Docs keep the code. Gmail and Word break it, but nobody is blamed. 1 MB takes under half a second."
- Slide 7: "Limits: stripping, screenshots, a stolen key."

## Demo

Run `bash refs/demo-live.sh`, press Enter per step.

| Steps | Who | Shows |
|---|---|---|
| 1–7 | Arham | make copies, they look the same |
| 8–10 | Yasir | trace, one paragraph, forgery |
| 11–13 | Hassaan | collusion, Gmail effect, strip |
| 14 | Arham | web page |

## Viva

- HMAC not signatures: only the sender verifies, tags are shorter.
- 64-bit tag: short frames, 2^-64 guess chance, no offline guessing.
- `compare_digest`: constant time.
- Per-doc key: a code can't move to another document.
- No ZWJ: it changes emoji.
- Weakness: anyone can strip the characters.
