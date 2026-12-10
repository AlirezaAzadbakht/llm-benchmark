#!/usr/bin/env bash
# Dev machine only: builds the portable Python the agent suite uses on GPU boxes.
# Output: vendor/pyenv-x86_64.tar.xz.part-* (committed; unpacked to .cache/pyenv on first agent run).
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONNOUSERSITE=1  # else pip "finds" packages in ~/.local and leaves them out of the bundle

PKGS="openpyxl pandas python-pptx XlsxWriter matplotlib"
asset=$(curl -fsSL https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest | python3 -c '
import json, sys
for a in json.load(sys.stdin)["assets"]:
    n = a["name"]
    if n.startswith("cpython-3.12.") and n.endswith("-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"):
        print(a["browser_download_url"]); break')
echo "python: $asset"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "$asset" | tar xz -C "$tmp"
"$tmp/python/bin/python3" -m pip install --quiet --no-cache-dir --disable-pip-version-check $PKGS

# Trim what an agent never needs.
lib="$tmp/python/lib/python3.12"
rm -rf "$lib/test" "$lib/idlelib" "$lib/tkinter" "$lib/turtledemo" "$tmp/python/lib/tcl"* "$tmp/python/lib/tk"* "$tmp/python/lib/itcl"* "$tmp/python/lib/thread"*
find "$tmp/python" -name __pycache__ -type d -prune -exec rm -rf {} +
find "$lib/site-packages" -path '*/tests' -type d -prune -exec rm -rf {} +
"$tmp/python/bin/python3" -m pip freeze > vendor/pyenv-x86_64.versions.txt
echo "$asset" >> vendor/pyenv-x86_64.versions.txt

rm -f vendor/pyenv-x86_64.tar.xz.part-*
tar -C "$tmp" -cf - python | xz -T0 -9 | split -b 45m - vendor/pyenv-x86_64.tar.xz.part-
ls -la vendor/
