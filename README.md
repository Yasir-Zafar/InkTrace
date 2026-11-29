# InkTrace

Leak tracing using invisible text watermarks. This is our term project for the Information Security course at FAST NUCES Lahore.

## About

Say you share a confidential text with ten people and it ends up somewhere it shouldn't. InkTrace lets you find out whose copy it was.

Before sending, each person gets their own copy with a short code hidden in it. The code is made of zero-width Unicode characters, so you can't see it and every copy looks the same. Later, if a copy leaks, you paste it into InkTrace and it reads the code back and tells you who it was given to.

The codes are signed with HMAC-SHA256 using a key that only the sender has. This means a recipient can't change their code to make it look like someone else leaked it. If a signature doesn't check out, the tool reports possible tampering and doesn't accuse anyone.

## How it works

- A code (a *frame*) holds a version, the document ID, the recipient ID and a 64-bit HMAC tag: 116 bits written as `U+200B` (0) and `U+200C` (1) between two `U+2060` WORD JOINER delimiters.
- The tag is made with a per-document key derived from the sender's master key, so a code can't be moved to another document or recipient without the key.
- Whole frames go into the gaps after ordinary spaces: in the first and last gap and in every 40th gap between. Even a copied paragraph usually carries a complete frame. Frames never go inside words, URLs, emoji or Urdu/Arabic text.
- Tracing reads every frame and checks each tag. It names a recipient only when a tag is valid.

| Outcome | Meaning |
|---|---|
| `traced` | Valid frames that all name one recipient |
| `collusion` | Valid frames naming more than one recipient (copies were merged) |
| `tampered` | Hidden frames found, but none are valid. Nobody is named |
| `unregistered` | A valid frame for a recipient who is not in this database |
| `not_found` | No frames at all (stripped or retyped) |

The full design is in [docs/architecture.md](docs/architecture.md).

## Setup

You need Python 3.11 or newer. Flask is the only runtime dependency; the core uses only the standard library.

### With Nix and direnv

```sh
direnv allow      # or: nix develop
```

The shell gives Python 3.12 with pytest, hypothesis and Flask, plus ruff and sqlite3. It puts `src/` on `PYTHONPATH` instead of installing the package, so use `python -m inktrace` wherever this README says `inktrace`.

### Without Nix

Linux and macOS:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

This installs the `inktrace` command.

## Using the CLI

The example below uses the fictional memo and recipients in [examples/](examples/). By default, everything is stored in `./inktrace.db`. To use another database, put `--db PATH` before the subcommand, for example `inktrace --db demo.db trace ...`.

```sh
# 1. Make the sender's secret key. Keep it private; *.hex and *.key are gitignored.
inktrace keygen --out key.hex

# 2. Register the document. Prints its ID (1 on a fresh database).
inktrace doc add --title "Project Lighthouse" --file examples/memo.txt

# 3. Add recipients from a CSV with a name,contact header, or one at a time.
inktrace recipients add --doc 1 --from-csv examples/recipients.csv
inktrace recipients add --doc 1 --name "Zara Ali" --contact zara@example.test

# 4. Make one watermarked copy per recipient.
inktrace embed --doc 1 --file examples/memo.txt --key key.hex --out-dir copies
#    -> copies/1-1-Amina_Rahman.txt, copies/1-2-Bilal_Khan.txt, ...

# 5. Trace a leaked copy.
inktrace trace --file copies/1-2-Bilal_Khan.txt --key key.hex
#    Leaked by: Bilal Khan (doc 1, recipient 2, 13 valid frame(s))

# Show the hidden characters, or remove them all (what an attacker would do).
inktrace inspect --file copies/1-2-Bilal_Khan.txt
inktrace strip --file copies/1-2-Bilal_Khan.txt --out stripped.txt
inktrace trace --file stripped.txt --key key.hex
#    No watermark found.
```

`embed` takes `--repeat-every N` to change how often frames repeat (default 40 gaps).

`inktrace trace` exits with a code that scripts can check:

| Exit code | Outcome |
|---|---|
| 0 | `traced` |
| 1 | `not_found` or `unregistered` |
| 2 | `tampered` |
| 3 | `collusion` |

Every trace is also logged in the database.

## Web demo

```sh
inktrace web --key key.hex          # add --port N to change the port
```

Then open <http://127.0.0.1:5000>. It only listens on localhost.

- **Embed:** choose a document and recipients to make their copies. Each copy has a copy button that keeps the hidden characters.
- **Trace:** paste any text to see the outcome card.

Both pages can show the hidden characters. The web demo uses the same database as the CLI, so register documents and recipients with the CLI first (steps 1-3 above).

## Demo script

```sh
bash scripts/demo.sh
```

The script builds a fresh workspace in `.demo/`. It makes a key, registers the memo and five recipients, embeds their copies, leaks the first 4,000 bytes of one copy, and traces it. On Windows, run it from Git Bash or WSL.

## Tests and evaluation

```sh
ruff check . && ruff format --check .
pytest --cov                       # unit, property and end-to-end tests
```

Each experiment regenerates its own files in [eval/results/](eval/results/):

| Command | What it measures | Results |
|---|---|---|
| `python -m eval.forgery` | Forged, rewritten and bit-flipped codes against 50 recipients (up to a minute) | [forgery.json](eval/results/forgery.json) |
| `python -m eval.run_attacks` | Stripping, Unicode normalization, partial copies, deletion, HTML round trip, forgeries | [attacks.csv](eval/results/attacks.csv) |
| `python -m eval.partial_leak` | How often a random snippet still traces, for each repeat interval | [partial_leak.md](eval/results/partial_leak.md) |
| `python -m eval.bench` | Embed/trace speed for 1 KB to 1 MB and the size overhead of frames | [bench.md](eval/results/bench.md) |
| `python -m eval.platform_check` | Builds a kit for the manual app tests and traces what came back (see [platforms.md](docs/results/platforms.md)) | [platforms.csv](eval/results/platforms.csv) |

### Results so far

- **No false accusations.** 1,000,000 random tags, 2,450 recipient-ID swaps and 5,800 single-bit edits named no one wrongly.
- **What survives.** NFC/NFKC normalization, collapsed whitespace, shuffled paragraphs and copying through HTML all still traced the right person. So did a copy with one frame edited, because the other frames were still valid.
- **What doesn't.** Stripping the zero-width characters or retyping the text gives `not_found`. Randomly deleting 10% of characters breaks every frame and gives `tampered`, which names nobody. These are the known limits.
- **Partial leaks.** At the default interval of 40, a random 40-word snippet traced at least 95% of the time.
- **Cost.** A 1 MB text embeds in about 0.5 s and traces in about 0.15 s. Frames are large, though: on the 501-word memo they add 50% to the character count and 150% to the UTF-8 size.
- **Real apps.** Copies sent through WhatsApp Web and Google Docs still traced the right person, whole or as one paragraph. Gmail and Word removed every U+200B (our 0-bit) and kept the other two characters, so every frame broke. The result was `tampered`, which is safe because nobody is named but means no trace. Details are in [docs/results/platforms.md](docs/results/platforms.md).

The [security analysis](docs/security-analysis.md) discusses these results, the threat model and the limitations.

## Project layout

```
src/inktrace/   zw.py (zero-width codec), crypto.py (keys, HMAC tags), payload.py (frames),
                embed.py, trace.py, store.py (SQLite), cli.py, web/ (Flask demo)
eval/           attack harness and experiments; results/ holds their output
tests/          pytest suite; fixtures/ holds the varied sample texts
examples/       fictional memo and recipients for the demo
docs/           architecture, security analysis, platform results, contributions
```

## Documentation

- [Architecture](docs/architecture.md): design, payload format, key hierarchy, diagrams, database schema
- [Security analysis](docs/security-analysis.md): threat model, results, limitations
- [Platform results](docs/results/platforms.md)
- [Development](docs/development.md): workflow and checks
- [Contributions](docs/contributions/)

## Team

- Arham Basit (23L-3016)
- Muhammad Hassaan Moazan (23L-3003)
- Yasir Zafar (23L-3029)
