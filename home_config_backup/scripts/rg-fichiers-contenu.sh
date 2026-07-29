#!/usr/bin/env bash
set -euo pipefail

if ! command -v rg >/dev/null 2>&1; then
  echo "Erreur: rg (ripgrep) n'est pas installe ou n'est pas dans le PATH." >&2
  exit 1
fi

if [ "$#" -lt 2 ] || [ "$#" -gt 3 ]; then
  echo "Usage: $0 <mot-dans-nom-fichier> <texte-dans-contenu> [dossier]" >&2
  echo "Exemple: $0 '-menu' 'uv run' ." >&2
  exit 2
fi

nom_fichier="$1"
texte_contenu="$2"
dossier="${3:-.}"

rg \
  --fixed-strings \
  --line-number \
  --with-filename \
  --glob "*${nom_fichier}*" \
  -- \
  "$texte_contenu" \
  "$dossier"
