#!/usr/bin/env sh
set -eu

if ! command -v tailscale >/dev/null 2>&1 || ! command -v ss >/dev/null 2>&1 || ! command -v timeout >/dev/null 2>&1; then
  echo "Se requieren tailscale, ss y timeout." >&2
  exit 2
fi

if [ "${1:-}" = "--stop" ]; then
  tailscale serve --https=443 http://127.0.0.1:8000 off
  tailscale serve --https=8443 https+insecure://127.0.0.1:8765 off
  tailscale serve --https=10000 https+insecure://127.0.0.1:8766 off
  tailscale serve status
  exit 0
fi

if [ "$#" -ne 0 ]; then
  echo "Uso: $0 [--stop]" >&2
  exit 2
fi

if ! tailscale status --json | python3 -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if (d.get("Self") or {}).get("Online") else 1)'; then
  echo "Tailscale no está conectado; no se configuró Serve." >&2
  exit 3
fi

if [ "$(tailscale serve status --json)" != "{}" ]; then
  echo "Ya existe configuración Tailscale Serve; inspecciónela antes de cambiarla." >&2
  exit 4
fi

for port in 8000 8765 8766; do
  if ! ss -H -ltn "sport = :$port" | grep -Fq "127.0.0.1:$port"; then
    echo "El servicio debe escuchar en 127.0.0.1:$port antes de publicarlo en el tailnet." >&2
    exit 5
  fi
done

if ! timeout 10s tailscale serve --bg --https=443 http://127.0.0.1:8000; then
  echo "Tailscale Serve no se pudo habilitar. Autorícelo en la consola del tailnet y vuelva a ejecutar el script." >&2
  exit 6
fi

if ! timeout 10s tailscale serve --bg --https=8443 https+insecure://127.0.0.1:8765; then
  echo "No se pudo publicar MJPEG; revise Serve y ejecute --stop antes de reintentar." >&2
  exit 7
fi

tailscale serve status
