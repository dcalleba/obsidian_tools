#!/usr/bin/env bash
set -euo pipefail

HOST="${HAS_HOST:-192.168.1.231}"
PORT="${HAS_PORT:-2222}"
USER="${HAS_USER:-root}"
KEY="${HAS_KEY:-$HOME/.ssh/id_ed25519_ha}"
REMOTE_DIR="${HAS_REMOTE_DIR:-/homeassistant/}"
LOCAL_DIR="${HAS_LOCAL_DIR:-$HOME/homeassistant/}"

RSYNC_ARGS=(-avz --progress)

usage() {
    cat <<'EOF'
Usage: ./down_has.sh [--dry-run] [--exclude-db]

Synchronise la configuration Home Assistant Green vers ~/homeassistant.

Options:
  --dry-run     Affiche ce qui serait copie sans rien modifier.
  --exclude-db  Ignore home-assistant_v2.db et ses fichiers associes.

Variables optionnelles:
  HAS_HOST, HAS_PORT, HAS_USER, HAS_KEY, HAS_REMOTE_DIR, HAS_LOCAL_DIR
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run)
            RSYNC_ARGS+=(-n --itemize-changes)
            ;;
        --exclude-db)
            RSYNC_ARGS+=(--exclude "home-assistant_v2.db*")
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Option inconnue: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
    shift
done

mkdir -p "$LOCAL_DIR"

rsync "${RSYNC_ARGS[@]}" \
    -e "ssh -i $KEY -p $PORT" \
    "$USER@$HOST:$REMOTE_DIR" \
    "$LOCAL_DIR"
