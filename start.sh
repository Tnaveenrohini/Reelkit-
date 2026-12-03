#!/bin/sh
cd "$(dirname "$0")"
exec python3 run_local.py "$@"
