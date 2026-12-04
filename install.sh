#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mode=full
wheelhouse=""
while (($#)); do
  case "$1" in
    --base) mode=base; shift ;;
    --offline) wheelhouse="${2:?wheelhouse path required}"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done
python="${PYTHON:-python3}"
tag="$("$python" -c 'import platform,sys; assert sys.version_info[:2] in ((3,11),(3,12)) and platform.machine().lower() in ("x86_64","amd64"); print(platform.system().lower()+"-"+str(sys.version_info.major)+"."+str(sys.version_info.minor))')"
lock="requirements/$tag-$mode.txt"
test -f "$lock" || { echo "Verified lock missing: $lock" >&2; exit 3; }
"$python" -m venv .venv
args=()
if [[ -n "$wheelhouse" ]]; then args=(--no-index --find-links "$wheelhouse"); fi
.venv/bin/python -m pip install "${args[@]}" --require-hashes -r "$lock"
.venv/bin/python -m pip install --no-deps --no-build-isolation --no-index .
.venv/bin/python -m aetherphysics doctor --json
