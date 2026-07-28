#!/usr/bin/env bash

SESSION="bdj"
PROJET="$HOME/Pythons/BDJ"
MEMO="$HOME/Desktop/obsidian/tmux_memo.md"

# Si la session existe déjà, on s'y attache
if tmux has-session -t "$SESSION" 2>/dev/null; then
    tmux attach -t "$SESSION"
    exit 0
fi

# Fenêtre principale
tmux new-session -d -s "$SESSION" -c "$PROJET" -n "fd"

# Pane 0 : application facturation
tmux send-keys -t "$SESSION:fd.0" \
    "clear; echo '=== FACTURATION ==='; uv run python -m bdj11.app" C-m

# Pane 1 : tests
tmux split-window -h -t "$SESSION:fd.0" -c "$PROJET"
tmux send-keys -t "$SESSION:fd.1" \
    "clear; echo '=== TESTS ==='; ~/scripts/tests.sh" C-m

# Pane 2 : mémo
tmux split-window -v -t "$SESSION:fd.1" -c "$PROJET"
tmux send-keys -t "$SESSION:fd.2" "less $MEMO" C-m

# Pane 3 : deuxième mémo
tmux split-window -v -t "$SESSION:fd.0" -c "$PROJET"
tmux send-keys -t "$SESSION:fd.3" "t" C-m

tmux select-layout -t "$SESSION:fd" tiled

# Fenêtre tb_nice
tmux new-window -t "$SESSION" -n "tb_nice" -c "$PROJET"
tmux send-keys -t "$SESSION:tb_nice" \
    "clear; echo '=== TB NICE ==='; uv run python tb_nice.py" C-m

# Revenir sur la fenêtre principale
tmux select-window -t "$SESSION:fd"
tmux select-pane -t "$SESSION:fd.0"

tmux attach -t "$SESSION"
