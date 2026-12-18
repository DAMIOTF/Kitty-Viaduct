#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp/test home" XDG_CONFIG_HOME="$tmp/test home/.config" XDG_STATE_HOME="$tmp/state"
unset KITTY_CONFIG_DIRECTORY
dest="$XDG_CONFIG_HOME/kitty"
mkdir -p "$dest"
echo '# existing config' > "$dest/kitty.conf"
echo 'echo hello' > "$HOME/.bashrc"
echo 'untouched' > "$dest/other"
./install.sh
./install.sh
[[ $(find "$XDG_STATE_HOME" -name manifest.json | wc -l) == 1 ]]
grep -q 'viaduct-close' "$dest/kitty.conf"
grep -q 'test home' "$dest/kitty.conf"
[[ $(cat "$HOME/.bashrc") == 'echo hello' ]]
(
    cd "$dest"
    kitty +runpy 'from kitty.config import load_config; from kitty.utils import resolved_shell; import os; o=load_config("kitty.conf"); assert resolved_shell(o)[-1]==os.getcwd()+"/bashrc",resolved_shell(o)'
    /usr/bin/bash -c 'source "$1"; declare -F __viaduct_prompt' bash "$dest/bashrc"
)
./install.sh --restore "$XDG_STATE_HOME"/viaduct/backup-*
[[ $(cat "$dest/kitty.conf") == '# existing config' ]]
[[ $(cat "$dest/other") == untouched && ! -e "$dest/tab_bar.py" ]]
echo 'Installation and restore passed.'
