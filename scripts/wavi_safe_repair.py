"""One deterministic, previously reviewed repair. Never execute model-produced code."""
from pathlib import Path
import argparse

# This exact two-line startup guard was accepted in PR #97.
# Only restore the guard if its original unique adjacent context is present.
PATH = "public/creator.js"
HEADER = "/* Batch downloads integrate with WaveRise's existing router and UI helpers. */\n(function () {\n"
BEFORE = "  'use strict';\n  const C=window.WRCreatorCore;\n"
AFTER = ("  'use strict';\n"
         "  // The public shell handles recovery if the main application script did not load.\n"
         "  if (typeof M === 'undefined') return;\n"
         "  const C=window.WRCreatorCore;\n")

def proposal(source):
    if source.startswith(HEADER + AFTER) and source.count(AFTER) == 1 and BEFORE not in source:
        return "already-present", source
    if not source.startswith(HEADER + BEFORE) or source.count(BEFORE) != 1 or "typeof M === 'undefined'" in source:
        return "unknown-source", source
    return "repair-available", source.replace(BEFORE, AFTER, 1)

def apply(root):
    path = root / PATH
    if path.is_symlink():
        raise ValueError("Unexpected symlink")
    original = path.read_bytes().decode("utf-8")
    status, repaired = proposal(original)
    if status == "repair-available":
        path.write_bytes(repaired.encode("utf-8"))
    return status

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(apply(args.root))
