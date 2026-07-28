#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_DIR="${ROOT_DIR}/home_config_backup"

DRY_RUN=0
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=1
fi

if [[ "${1:-}" != "" && "${1:-}" != "--dry-run" ]]; then
  echo "Usage: $0 [--dry-run]" >&2
  exit 2
fi

ZSHRC_SOURCE="${HOME}/.zshrc"
SCRIPTS_SOURCE="${HOME}/scripts"

if [[ ! -f "${ZSHRC_SOURCE}" ]]; then
  echo "Missing source file: ${ZSHRC_SOURCE}" >&2
  exit 1
fi

if [[ ! -d "${SCRIPTS_SOURCE}" ]]; then
  echo "Missing source directory: ${SCRIPTS_SOURCE}" >&2
  exit 1
fi

mkdir -p "${BACKUP_DIR}/scripts"

RSYNC_ARGS=(
  -a
  --delete
  --exclude ".git/"
  --exclude ".DS_Store"
  --exclude "*.log"
)

if [[ "${DRY_RUN}" == "1" ]]; then
  RSYNC_ARGS+=(--dry-run --itemize-changes)
  echo "Dry run: ${ZSHRC_SOURCE} -> ${BACKUP_DIR}/zshrc"
else
  cp -p "${ZSHRC_SOURCE}" "${BACKUP_DIR}/zshrc"
fi

rsync "${RSYNC_ARGS[@]}" "${SCRIPTS_SOURCE}/" "${BACKUP_DIR}/scripts/"

echo "Backup target: ${BACKUP_DIR}"
