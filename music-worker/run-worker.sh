#!/usr/bin/env bash
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
engine="$(realpath -- "${1:?Usage: bash run-worker.sh /path/to/dedicated-engine-checkout}")"
pin=2e59c9d00d62c86ddb3d3b779203a20663f001f7
: "${WAVERISE_MUSIC_ENGINE_KEY:?Set in the host secret manager}"
[[ "$(git -C "$engine" rev-parse HEAD)" == "$pin" ]] || { echo "Wrong ACE-Step checkout" >&2; exit 1; }
cd -- "$engine"
env -u WAVERISE_MUSIC_ENGINE_KEY uv sync --python 3.12 --frozen
venv="$engine/.venv/bin/python"
# Only the trusted HTTP process should see the bearer key, not bootstrapping or inference.
env -u WAVERISE_MUSIC_ENGINE_KEY "$venv" - "$pin" <<'PY'
import subprocess
import sys
from pathlib import Path
import torch
if not torch.cuda.is_available():
    raise SystemExit("CUDA GPU not detected")
if torch.cuda.get_device_capability(0)[0] < 8:
    file = Path("acestep/core/generation/handler/init_service_orchestrator.py")
    base = subprocess.check_output(["git", "show", f"{sys.argv[1]}:{file}"], text=True)
    old = "self.dtype = torch.float16"
    if base.count(old) != 1:
        raise SystemExit("Pinned precision code changed")
    updated = base.replace(old, "self.dtype = torch.float32", 1)
    if file.read_text(encoding="utf-8") not in (base, updated):
        raise SystemExit("Use an unmodified, dedicated engine checkout")
    file.write_text(updated, encoding="utf-8")
PY
exec "$venv" -m uvicorn --app-dir "$here" service:create_app --factory \
    --host 127.0.0.1 --port 8091 --workers 1 --no-access-log
