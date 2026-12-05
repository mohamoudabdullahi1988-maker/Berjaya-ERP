#!/usr/bin/env bash
# Launch from an extracted, pinned release as root on the VPS.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
for program in python3 sudo supervisorctl rsync curl; do
    command -v "$program" >/dev/null || { echo "Missing VPS dependency: $program" >&2; exit 1; }
done
exec python3 -u release.py "$@"
