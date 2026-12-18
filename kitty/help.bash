printf '\e[1;94m     Viaduct    \e[0;38;5;250mHold Ctrl + Shift and press a key below\e[0m\n\n'
while IFS='|' read -r key description; do
    printf '  \e[1;33m%-14s\e[0m%s\n' "$key" "$description"
done <<'KEYS'
,|Open settings
T|Open a tab in the current directory
PgUp / PgDn|Previous / next tab
F2 / F3|Rename / select tab
Enter / J|Split right / below
Arrow keys|Focus an adjacent pane
Z|Zoom or restore a pane
O|Open the current directory in the file manager
G|Show the last command output
H|Browse scrollback
U|Insert a Unicode character
F4|Open htop
F9 / F10|Decrease / increase opacity
F11|Reset opacity
KEYS
printf '\n  \e[90mPress any key to close this overlay\e[0m'
read -rsn1
