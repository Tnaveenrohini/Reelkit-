#!/usr/bin/env bash
# Tests are executed in a disposable, networkless container, never in the
# workflow shell. No credentials, git metadata or writable checkout are mounted.
set -euo pipefail
work="$(mktemp -d "${RUNNER_TEMP:-/tmp}/wavi-test.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/source" "$work/image"
git archive HEAD | tar -x -C "$work/source"
chmod 755 "$work" "$work/source"
git -C "$work/source" apply "$PWD/wavi-proposal/proposal.patch"
case "${WAVI_AREA:?}" in
  telugu-chat|guide-content)
    cp requirements.txt "$work/image/"
    cat >"$work/image/Dockerfile" <<'DOCKER'
FROM python:3.12-slim-bookworm
COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt pytest
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/project HOME=/tmp
DOCKER
    if [[ "$WAVI_AREA" == "guide-content" ]]; then
      command=(python -m pytest -p no:cacheprovider -q tests/test_public_audit.py tests/test_seo_lang.py tests/test_admin_manage.py)
    else
      command=(python -m pytest -p no:cacheprovider -q tests/test_bot.py tests/test_bot_protection.py)
    fi
    ;;
  batch-tools|notice-style|creator-tools|reel-preview)
    cp tests/package.json tests/package-lock.json "$work/image/"
    cat >"$work/image/Dockerfile" <<'DOCKER'
FROM node:24-bookworm-slim
WORKDIR /tooling
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund --ignore-scripts
ENV NODE_PATH=/tooling/node_modules HOME=/tmp
DOCKER
    if [[ "$WAVI_AREA" == "reel-preview" ]]; then
      command=(node --test tests/reel-safe-zone.test.cjs tests/creator-ui.test.cjs)
    else
      command=(node --test tests/admin-ui.test.cjs tests/creator-core.test.cjs tests/creator-ui.test.cjs tests/desktop-ad.test.cjs)
    fi
    ;;
  *) echo "Unsupported test area."; exit 1 ;;
esac
docker build -q -t wavi-test-runner "$work/image"
docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --pids-limit 128 --memory 2g --cpus 2 \
  --user 65534:65534 --tmpfs /tmp:rw,nosuid,nodev,size=128m \
  -v "$work/source:/project:ro" -w /project wavi-test-runner "${command[@]}" \
  >"$work/test-output.txt" 2>&1 || {
    echo "The isolated regression tests returned a failure."
    exit 1
  }
echo "Isolated regression tests passed."
