#!/bin/sh
# Install the Route CLI for the current macOS user.
set -eu
case "$(uname -s):$(uname -m)" in
    Darwin:arm64) target=aarch64-apple-darwin; digest=5aeca67f2283f75235de40d0bd9c0a5bbc5fce23b6d48b3bf9fa1b2db08382ca ;;
    Darwin:x86_64) target=x86_64-apple-darwin; digest=617a3211261b0fc739562f0071aa34e9739797c510208ede8e2977c30903d041 ;;
    *) echo 'Use install.sh on macOS or install.ps1 on Windows.' >&2; exit 1 ;;
esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
meter=--silent
if [ -t 2 ]; then meter=--progress-bar; fi
download() {
    curl "$meter" --proto '=https' --fail --show-error --location \
        --connect-timeout 15 --speed-limit 1024 --speed-time 30 --retry 2 "$1" -o "$2"
}
echo 'Route for Codex'
echo 'Downloading the installer runtime…'
download "https://github.com/astral-sh/uv/releases/download/0.13.9/uv-$target.tar.gz" "$tmp/uv.tar.gz"
printf '%s  %s\n' "$digest" "$tmp/uv.tar.gz" | shasum -a 256 --status -c - || { echo "Installer runtime checksum mismatch" >&2; exit 1; }
tar -xzf "$tmp/uv.tar.gz" -C "$tmp" "uv-$target/uv"
uv="$tmp/uv-$target/uv"
route_commit='259e1fec44aca198bc0db9f22f542e9c7b7a3efa'
route_digest='d1f90a98256206ac74728777e107d545d5f5d3e31cd20333385215aa9c28969f'
printf 'Downloading Route at %s...\n' "$route_commit"
download "https://codeload.github.com/samikd35/route-codex/zip/$route_commit" "$tmp/route.zip"
printf '%s  %s\n' "$route_digest" "$tmp/route.zip" | shasum -a 256 --status -c - || { echo 'Route source checksum mismatch' >&2; exit 1; }
unzip -q "$tmp/route.zip" -d "$tmp"
source_dir="$tmp/route-codex-$route_commit"
# Ignore the caller's project pin and virtual environment when choosing Python.
if python=$("$uv" --no-config python find --system --no-python-downloads 3.13 2>/dev/null); then
    echo 'Using installed Python 3.13…'
    "$python" -I "$source_dir/tools/install_cli.py" "$uv" "$@"
else
    echo 'Downloading Python 3.13 for Route…'
    "$uv" --no-config run --no-project --managed-python --python 3.13 -- python -I "$source_dir/tools/install_cli.py" "$uv" "$@"
fi
