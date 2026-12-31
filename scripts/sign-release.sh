#!/usr/bin/env bash
# Sign the archives of a draft release: scripts/sign-release.sh v4.3
# Downloads what CI attached, checks it, signs a list of versions and checksums, and
# uploads alvidaa-release.json + .sig to the draft. Publishing stays a separate step.
# Set ALVIDAA_SIGNING_KEY to use a key other than server/keys/release-main.key.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TAG=${1:?"usage: $0 <tag>"}
KEY=${ALVIDAA_SIGNING_KEY:-$ROOT/server/keys/release-main.key}
INSTALLER="$ROOT/backends/directfb-launcher/tv-runner/install-standalone.py"
export GH_REPO=${GH_REPO:-carteakey/alvidaa}

[ -f "$KEY" ] || { echo "No signing key at $KEY" >&2; exit 1; }
[ "$(gh release view "$TAG" --json isDraft --jq .isDraft)" = true ] ||
    { echo "$TAG is not a draft; published releases are never changed" >&2; exit 1; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
gh release download "$TAG" --dir "$WORK" --pattern '*-armv7.tar.gz*'
(cd "$WORK" && sha256sum -c ./*.sha256)
python3 "$INSTALLER" doctor --bundle "$WORK/alvidaa-directfb-armv7.tar.gz" >/dev/null

python3 "$INSTALLER" release-manifest "$WORK" --release "$TAG"
cat "$WORK/alvidaa-release.json"
echo "Signing $TAG with $KEY"
openssl dgst -sha256 -sign "$KEY" -out "$WORK/alvidaa-release.json.sig" "$WORK/alvidaa-release.json"
# Same check as `./alvidaa update`, against the public keys in this checkout.
python3 "$INSTALLER" verify-release "$WORK" --release "$TAG"

gh release upload "$TAG" "$WORK/alvidaa-release.json" "$WORK/alvidaa-release.json.sig"
echo "Signed. Review the draft, then publish it: gh release edit $TAG --draft=false --latest"
