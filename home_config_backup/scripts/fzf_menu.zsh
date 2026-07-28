#!/bin/zsh

# Fonction commune pour les menus "libellé | commande".
# fzf ne reçoit que les libellés, donc le séparateur reste invisible.

fzf_menu_run() {
    local title="$1"
    local prompt="$2"
    local entries="$3"
    local mode="${4:-direct}"
    local restart_cmd="${5:-$0}"
    local choice cmd pattern exit_status

    clear
    printf "\n=== %s ===\n\n" "$title"

    choice=$(printf "%s\n" "$entries" \
        | sed 's/[[:space:]]*|.*//' \
        | sort -fV \
        | FZF_DEFAULT_OPTS="" fzf --no-sort --layout=reverse --height=100% --border --prompt="$prompt") || exit 0

    [[ -z "$choice" ]] && exit 0

    cmd=$(printf "%s\n" "$entries" \
        | awk -F'[[:space:]]*[|][[:space:]]*' -v choice="$choice" '$1 == choice { print substr($0, index($0, "|") + 1); exit }')
    cmd=${cmd# }

    [[ -z "$cmd" ]] && exit 0

    clear
    printf "\n=== COMMANDE SÉLECTIONNÉE ===\n\n"
    printf "%s\n\n" "$cmd"

    if [[ "$cmd" == *"MOT"* ]]; then
        printf "Texte à rechercher : "
        read pattern

        [[ -z "$pattern" ]] && exit 0

        cmd=${cmd//MOT/$pattern}
    fi

    printf "\n=== EXÉCUTION ===\n\n"
    printf "%s\n\n" "$cmd"

    if [[ "$mode" == "less" ]]; then
        set +e
        eval "$cmd" | less -R
        exit_status=${pipestatus[1]}
        set -e

        printf "\n\n--- terminé (code: %s) ---\n" "$exit_status"
        printf "Appuyez sur Entrée pour revenir au menu..."
        read
        exec zsh "$restart_cmd"
    fi

    set +e
    eval "$cmd"
    exit_status=$?
    set -e

    printf "\n\n--- terminé (code: %s) ---\n" "$exit_status"
    printf "Appuyez sur une touche pour revenir aux panes..."
    read -k 1 _
    printf "\n"
    exec zsh "$restart_cmd"
}
