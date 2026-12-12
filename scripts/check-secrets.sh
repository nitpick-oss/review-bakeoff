#!/usr/bin/env bash
# Fails when any tracked or staged file holds a key. A scan that only prints does not stop `git commit`,
# so this exits non-zero and the commit hook and CI both run it.
set -euo pipefail
cd "$(dirname "$0")/.."
files=$(git ls-files --cached --others --exclude-standard)
python3 - "$files" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, ".")
from bakeoff.scrub import leaks
paths = [Path(p) for p in sys.argv[1].split("\n") if p]
bad = leaks(paths, env={})
if bad:
    print("key-shaped text found:\n  " + "\n  ".join(bad), file=sys.stderr)
    sys.exit(1)
print(f"no key-shaped text in {len(paths)} files")
PY
