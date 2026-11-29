"""Run the CLI with ``python -m inktrace`` (used in the Nix shell, where it is not installed)."""

from inktrace.cli import main

raise SystemExit(main())
