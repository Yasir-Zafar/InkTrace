"""Run the standard attack matrix against a real InkTrace copy."""

from __future__ import annotations

import csv
from pathlib import Path

from eval.attacks import DEFAULT_ATTACKS
from inktrace.crypto import generate_key
from inktrace.embed import embed
from inktrace.trace import trace


def main() -> None:
    plain = Path("examples/memo.txt").read_text(encoding="utf-8")
    key = generate_key()
    marked = embed(plain, 1, 1, key)
    output = Path("eval/results/attacks.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["attack", "outcome", "valid", "invalid", "broken"]
        )
        writer.writeheader()
        for name, attack in DEFAULT_ATTACKS.items():
            result = trace(
                attack(marked),
                key,
                lambda doc, recipient: "Demo" if (doc, recipient) == (1, 1) else None,
            )
            writer.writerow(
                {
                    "attack": name,
                    "outcome": result.outcome.value,
                    "valid": result.valid,
                    "invalid": result.invalid,
                    "broken": result.broken,
                }
            )
    print(output)


if __name__ == "__main__":
    main()
