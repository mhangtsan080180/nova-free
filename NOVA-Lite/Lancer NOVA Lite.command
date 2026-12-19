#!/bin/sh
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  printf '%s\n' 'Python 3 est requis : https://www.python.org/downloads/macos/'
  exit 1
fi
if ! python3 -B -c 'import sys, ssl, sqlite3, http.server, fcntl; sys.exit(sys.version_info < (3, 9))'; then
  printf '%s\n' 'Python 3.9+ (SSL, SQLite, fcntl) requis. Aucun paquet installé.' >&2
  exit 1
fi
printf '%s\n' 'Python : OK. Aucun paquet pip tiers requis.'
for tool in ffmpeg ffprobe; do
  if command -v "$tool" >/dev/null 2>&1 || [ -x "/usr/local/bin/$tool" ] || [ -x "/opt/homebrew/bin/$tool" ]; then
    printf '%s : %s\n' "$tool" 'disponible'
  else
    printf '%s : %s\n' "$tool" 'absent (fonction vidéo concernée indisponible)'
  fi
done
if [ "${1:-}" = "--check" ]; then exit 0; fi
exec python3 -B nova_lite.py
