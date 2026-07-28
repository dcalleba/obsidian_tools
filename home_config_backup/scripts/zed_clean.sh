osascript -e 'tell application "Zed" to activate' \
  -e 'delay 0.3' \
  -e 'tell application "System Events" to keystroke "p" using {command down, shift down}' \
  -e 'delay 0.3' \
  -e 'set the clipboard to "workspace: close all items and panes"' \
  -e 'tell application "System Events" to keystroke "v" using command down' \
  -e 'delay 0.2' \
  -e 'tell application "System Events" to key code 36'
