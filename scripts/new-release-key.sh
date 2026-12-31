#!/usr/bin/env bash
# Create a password-protected release signing key. Run it yourself, in a terminal:
#   scripts/new-release-key.sh main                      # -> server/keys/release-main.key (gitignored)
#   scripts/new-release-key.sh backup /path/on/usb.key   # keep this one off this computer
# Only the public half goes into the repository. Never commit or share the .key file.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME=${1:-}
case "$NAME" in
    main) KEY=${2:-$ROOT/server/keys/release-main.key} ;;
    backup) KEY=${2:?"usage: $0 backup <path outside this computer, such as a USB stick>"} ;;
    *) echo "usage: $0 main [path] | backup <path>" >&2; exit 2 ;;
esac
PUBLIC="$ROOT/backends/directfb-launcher/release-keys/$NAME.pub"

for file in "$KEY" "$PUBLIC"; do
    # Replacing a key would strand every launcher that trusts the old one.
    if [ -e "$file" ]; then echo "$file already exists; not replacing it" >&2; exit 1; fi
done
mkdir -p "$(dirname "$KEY")"
umask 077
trap 'rm -f "$KEY.tmp" "$PUBLIC.tmp"' EXIT

echo "Choose a password for the $NAME key. If you forget it, the key is useless."
# The unencrypted key only ever exists in this pipe, never on disk.
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 |
    openssl pkcs8 -topk8 -v2 aes-256-cbc -v2prf hmacWithSHA256 -iter 1000000 -out "$KEY.tmp"
echo "Enter it once more to check it and write the public key."
openssl pkey -in "$KEY.tmp" -pubout -out "$PUBLIC.tmp"
chmod 644 "$PUBLIC.tmp"
mv "$KEY.tmp" "$KEY"
mv "$PUBLIC.tmp" "$PUBLIC"
echo "Private key: $KEY"
echo "Public key:  $PUBLIC (commit this one)"
