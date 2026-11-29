# InkTrace — presentation script (5–7 min)

About 3.5 min of slides, then about 3 min of demo. Speak, don't read the slides.
Before class, keep these open: the slides, the report (`docs/security-analysis.md`), the code in the editor, and a terminal in the dev shell.

---

## Slide 1 — Title (Yasir, ~10 s)

"Assalam o alaikum. We are group 9. Our project is InkTrace. It finds out who leaked a text message."

## Slide 2 — Problem (Yasir, ~30 s)

"Say a company sends a confidential memo to five people, and it shows up on WhatsApp the next day.
Encryption doesn't help here. All five were allowed to read it, so any of them could leak it.
What we want to know is: whose copy was it?"

## Slide 3 — Our idea (Yasir, ~40 s)

"Before sending, we give every person their own copy. Each copy carries a hidden code that says who it was sent to and which document it is.
We sign the code with HMAC-SHA256. Only the sender has the key, so nobody else can make a valid code.
The code is written with zero-width Unicode characters. They take up no space, so all five copies look exactly the same.
A code is 118 invisible characters: version, document ID, recipient ID and a 64-bit tag."

## Slide 4 — How it works (Arham, ~40 s)

"Embedding puts the code into the spaces between words, only between plain English words, never inside a word, an emoji or Urdu text.
It repeats the code every 40 words. So if someone copies only part of the text, there's usually still a full code inside.
Tracing finds every code, checks each signature and looks the person up in our SQLite database.
The main rule: if a signature doesn't check out, we never name anyone. We report possible tampering instead.
You can use it from the command line or from a small web page."

## Slide 5 — Attacks (Arham, ~30 s)

"Then we attacked our own system.
We tried a million random tags, swapped recipient IDs and flipped single bits. None of them blamed the wrong person.
A partial copy still traces. A 40-word piece is enough 95% of the time.
But if someone deletes the hidden characters with a script, or retypes the text, the code is gone."

## Slide 6 — Real apps (Hassaan, ~40 s)

"We sent copies through real apps and traced what came back.
WhatsApp and Google Docs kept every code, so we found the right person.
Gmail and Word removed one of our three characters, U+200B. That broke every code. The result was 'possible tampering', so nobody was wrongly blamed, but we couldn't trace it either.
The fix would be to use only the characters that survived.
It's also fast: one megabyte of text takes under half a second."

## Slide 7 — Limits (Hassaan, ~20 s)

"So it has limits. If you know the trick, you can strip the characters. Screenshots and retyping remove them.
And everything depends on the key. If the key is stolen, anyone can make valid codes."

## Slide 8 — Demo (all, ~3 min)

Run `bash refs/demo-live.sh` from the repo root inside the dev shell. Press Enter for each step.
Steps are already split by person below. If short on time, skip steps 6, 7 and 13.

| Step | Who | Show | Say |
|---|---|---|---|
| 1–4 | Arham | key, memo, 5 recipients, 5 copies | "The sender makes a key, registers the memo and makes one copy per person." |
| 5–6 | Arham | copies look the same, but `cmp` says they differ | "They look identical, but the bytes differ." |
| 7 | Arham | hidden characters made visible | "These are the hidden characters." |
| 8 | Yasir | `Leaked by: Bilal Khan (13 valid frames)` | "Bilal leaked his copy, and we find him." |
| 9 | Yasir | one paragraph → still Bilal (2 frames) | "Even one paragraph is enough." |
| 10 | Yasir | forged codes → `Possible tampering`, 13 bad tags | "An attacker made codes with his own key. The signatures fail, so nobody is blamed." |
| 11 | Hassaan | Amina + Chen merged → `possible collusion` | "Two people mixed their copies. We see both and don't pick one." |
| 12 | Hassaan | U+200B removed → `Possible tampering` | "This is what Gmail and Word did to us." |
| 13 | Hassaan | stripped → `No watermark found` | "And this is the limit: strip everything and the code is gone." |
| 14 | Arham | web page at http://127.0.0.1:5000 | Trace page: open `.demo/live/copies/1-2-Bilal_Khan.txt`, copy all, paste, Trace → Bilal. |

Optional, only if the internet works: send Fatima's copy to yourself on WhatsApp Web, copy it back and paste it into the Trace page. It traces to Fatima.

---

## Viva prep: likely questions

- **Why HMAC and not a digital signature?** Only the sender needs to check codes. HMAC is in the stdlib and fast, and its tag is short. A signature would make every code much longer. (`src/inktrace/crypto.py`)
- **Why cut the tag to 64 bits?** It keeps a code at 118 characters. A random guess passes with probability 2^-64, and an attacker can't test guesses offline without the key.
- **Why `hmac.compare_digest`?** It compares in constant time, so timing doesn't leak how many bytes of the tag matched.
- **What is the per-document key for?** `K_doc = HMAC(K, "inktrace-doc" || doc_id)`. A code copied from one document never verifies for another.
- **Which characters?** U+200B = 0, U+200C = 1, U+2060 = start/end. We don't use U+200D (ZWJ) because it changes how emoji look, or U+FEFF because tools strip it as a byte order mark. (`src/inktrace/zw.py`)
- **Where do codes go?** After a space, with plain ASCII on both sides: the first gap, the last gap and every 40th gap. Never inside words, emoji, Urdu or URLs. (`src/inktrace/embed.py`)
- **How do you know the text didn't change?** If you remove all the zero-width characters, you get the exact original back. The tests check this on every input.
- **What are the five outcomes?** TRACED, COLLUSION, TAMPERED, UNREGISTERED, NOT_FOUND. Only a frame with a valid tag can name a person. (`src/inktrace/trace.py`)
- **What if two people collude?** We report both names as possible collusion. We can't tell which one leaked.
- **Where is the key stored?** In a file or the `INKTRACE_KEY` env var. It's never in the database or in git.
- **Biggest weakness?** Stripping. Anyone who knows about zero-width characters can delete them with one line of code. It's a tracing aid, not DRM.
- **Where do the numbers come from?** Scripts in `eval/`. Results are in `eval/results/` and can be reproduced.
