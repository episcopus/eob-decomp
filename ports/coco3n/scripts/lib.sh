#!/usr/bin/env bash
# Shared helpers (the docker and ROM parts of ports/coco3/scripts/lib.sh). ports/coco3n is the root of
# the native port's workflow: every path is relative to it. lwasm, decb and chdman run in the
# jamieleecho/coco-dev image (this folder is /work there, the repository /repo, read only); XRoar runs
# on the host; MAME runs headless in the image (no window on the Mac).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${COCO_DEV_IMAGE:-jamieleecho/coco-dev:latest}"
PY="$ROOT/../../.venv/bin/python"

docker_run() {
  command -v docker >/dev/null 2>&1 || { echo "docker is not on PATH" >&2; exit 1; }
  docker info >/dev/null 2>&1 || { echo "the docker daemon is not running" >&2; exit 1; }
  docker run --rm -i -v "$ROOT:/work" -v "$ROOT/../..:/repo:ro" -w /work -e HOME=/tmp --user "$(id -u):$(id -g)" "$IMAGE" "$@"
}

# The ROM folder: roms/ here, else ports/coco3's (the same files).
rom_dir() {
  if [ -f "$ROOT/roms/coco3.rom" ]; then echo "$ROOT/roms"
  elif [ -f "$ROOT/../coco3/roms/coco3.rom" ]; then (cd "$ROOT/../coco3/roms" && pwd)
  else echo ""; fi
}
