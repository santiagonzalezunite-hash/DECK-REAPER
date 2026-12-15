#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
CERT_DIR="$SCRIPT_DIR/../agent/security/certificates"
CERT_FILE="$CERT_DIR/server.crt"
KEY_FILE="$CERT_DIR/server.key"
LAN_IP="${1:-$(hostname -I | awk '{print $1}')}"

if [ -e "$CERT_FILE" ] || [ -e "$KEY_FILE" ]; then
  echo "Refusing to overwrite an existing certificate or private key." >&2
  exit 2
fi

if [ -z "$LAN_IP" ]; then
  echo "Pass the PC's LAN IP as the first argument." >&2
  exit 2
fi

mkdir -p "$CERT_DIR"
openssl req -x509 -newkey rsa:3072 -nodes -days 90 \
  -keyout "$KEY_FILE" \
  -out "$CERT_FILE" \
  -subj "/CN=DECK REMOTE AI Development" \
  -addext "subjectAltName=IP:${LAN_IP},IP:127.0.0.1,DNS:localhost"
chmod 600 "$KEY_FILE"
chmod 644 "$CERT_FILE"
printf 'Created a development TLS certificate for %s.\n' "$LAN_IP"
