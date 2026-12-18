# A local Bash configuration may already have sourced the prompt.
if [[ ${__viaduct_loaded:-} == 1 ]]; then return; fi
__viaduct_loaded=1
__viaduct_hidden=" "
while IFS= read -r __viaduct_line; do
    if [[ $__viaduct_line == '# viaduct-hide '* ]]; then
        __viaduct_hidden=" ${__viaduct_line:15} "
    fi
done < "${BASH_SOURCE[0]%/*}"/kitty.conf
unset __viaduct_line

# Viaduct • interactive Kitty sessions only
__viaduct_start() {
    local uptime minutes hours ram total available key value rest
    read -r uptime rest </proc/uptime
    minutes=$(( ${uptime%.*} / 60 ))
    hours=$(( minutes / 60 ))
    while read -r key value rest; do
        case $key in
            MemTotal:) total=$value ;;
            MemAvailable:) available=$value; break ;;
        esac
    done </proc/meminfo
    ram="$(( (total-available)/1048576 )) / $(( (total+524288)/1048576 )) GiB"
    local -a info=(
        "\e[1;97m${USER}  \e[0;33m@  \e[1;97m${HOSTNAME%%.*}"
        ""
        "\e[94m󰣇  System    \e[0mArch Linux  ·  ${XDG_CURRENT_DESKTOP:-Linux}"
        "\e[94m  Shell     \e[0mBash ${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}  ·  Kitty"
        "\e[94m󰍛  Memory    \e[0m$ram"
        "\e[94m󰥔  Uptime    \e[0m${hours} h $(( minutes % 60 )) min"
    )
    local i=0 j line
    local -a fields=(user gap system shell ram time) visible=()
    for j in "${!fields[@]}"; do
        [[ $__viaduct_hidden == *" ${fields[j]} "* ]] && continue
        [[ $j == 1 && ${#visible[@]} == 0 ]] && continue
        visible+=("${info[j]}")
    done
    if [[ $__viaduct_hidden == *" art "* ]]; then
        for line in "${visible[@]}"; do printf '  %b\e[0m\n' "$line"; done
    else
        while IFS= read -r line; do
            printf '  %s\e[0m     %b\e[0m\n' "$line" "${visible[i++]:-}"
        done < "${BASH_SOURCE[0]%/*}"/viaduct.ansi
    fi
    printf '\n'
}
if [[ $__viaduct_hidden != *" start "* && -t 1 && -z ${BASH_EXECUTION_STRING:-} && -z ${VIADUCT_STARTED:-} && $COLUMNS -ge 64 && $LINES -ge 15 ]]; then
    VIADUCT_STARTED=1
    __viaduct_start
fi
unset -f __viaduct_start

__viaduct_prompt() {
    local status=$? branch
    PS1='\[\e[1;94m\]󰉋  \w\[\e[0m\]'
    if [[ $__viaduct_hidden != *" git "* ]] && branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null || git rev-parse --short HEAD 2>/dev/null); then
        __viaduct_branch=$branch
        PS1+='  \[\e[35m\] ${__viaduct_branch}\[\e[0m\]'
    fi
    if [[ $__viaduct_hidden != *" venv "* && -n ${VIRTUAL_ENV:-} ]]; then
        PS1+='  \[\e[36m\] ${VIRTUAL_ENV##*/}\[\e[0m\]'
    fi
    if [[ $__viaduct_hidden != *" error "* ]] && (( status )); then
        PS1+="  \[\e[31m\]✗ $status\[\e[0m\]"
    fi
    PS1+='\n\[\e[1;33m\]❯\[\e[0m\] '
    return "$status"
}
[[ " ${PROMPT_COMMAND[*]} " == *' __viaduct_prompt '* ]] || PROMPT_COMMAND=(__viaduct_prompt "${PROMPT_COMMAND[@]}")
