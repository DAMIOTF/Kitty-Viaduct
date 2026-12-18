#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if (( EUID == 0 )); then
    echo "Run as your desktop user. Only pacman needs sudo." >&2
    exit 1
fi

case "${1:-}" in
    --restore)
        [[ $# == 2 ]] || { echo "Usage: ./install.sh --restore BACKUP" >&2; exit 2; }
        exec /usr/bin/python -B tools/install.py --restore "$2" ;;
    --help|-h)
        echo "Usage: ./install.sh [--restore BACKUP]"
        exit 0 ;;
    '') ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
esac
if ! command -v pacman >/dev/null; then
    echo "This installer targets Arch Linux with pacman." >&2
    exit 1
fi

packages=(kitty kitty-shell-integration kitty-terminfo bash python python-gobject
          python-cairo gtk4 libadwaita ttf-jetbrains-mono-nerd ttf-firacode-nerd
          adwaita-fonts git htop xdg-utils less)
missing=()
for pkg in "${packages[@]}"; do
    pacman -Qq "$pkg" &>/dev/null || missing+=("$pkg")
done
if (( ${#missing[@]} )); then
    printf 'Missing packages: %s\n' "${missing[*]}"
    sudo pacman -S --needed "${missing[@]}"
fi

exec /usr/bin/python -B tools/install.py
