# bash tab-completion for create_latex
# Copyright (c) 2026 Gabriel André Araújo, https://github.com/n0t1cs/create_latex (MIT License, see LICENSE)
_create_latex_profiles() {
  local conf="${CREATE_LATEX_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/create_latex/config}"
  sed -n 's/^[[:space:]]*\[[[:space:]]*profile[[:space:]]\+\([A-Za-z0-9_.-]*\)[[:space:]]*\].*/\1/p' "$conf" 2>/dev/null
}

_create_latex() {
  local cur=${COMP_WORDS[COMP_CWORD]} prev=${COMP_WORDS[COMP_CWORD-1]}
  local tdir="${CREATE_LATEX_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/create_latex}/templates"
  local first=${COMP_WORDS[1]:-}
  local templates
  templates=$(ls "$tdir" 2>/dev/null | grep -v '^_')

  case $first in
    --export)
      (( COMP_CWORD == 2 )) && COMPREPLY=($(compgen -W "overleaf" -- "$cur"))
      return ;;
    --install-class|--add-template)
      (( COMP_CWORD >= 3 )) && COMPREPLY=($(compgen -f -- "$cur"))
      return ;;
    --remove-template)
      (( COMP_CWORD == 2 )) && COMPREPLY=($(compgen -W "$templates" -- "$cur"))
      return ;;
  esac

  if [[ $prev == -p || $prev == --profile || $prev == --from ]]; then
    COMPREPLY=($(compgen -W "$(_create_latex_profiles)" -- "$cur"))
    return
  fi
  if [[ $prev == -t || $prev == --template ]]; then
    COMPREPLY=($(compgen -W "$templates" -- "$cur"))
    return
  fi

  if [[ $cur == -* ]]; then
    COMPREPLY=($(compgen -W "--profile --template --info --export --from --local --list --profiles --install-class --add-template --remove-template --help --version" -- "$cur"))
    return
  fi

  # template name = 2nd positional argument (option values are skipped)
  local pos=0 i w
  for (( i = 1; i < COMP_CWORD; i++ )); do
    w=${COMP_WORDS[i]}
    if [[ $w == -p || $w == --profile || $w == -t || $w == --template || $w == --from ]]; then (( i++ )); continue; fi
    [[ $w == -* ]] || pos=$((pos + 1))
  done
  (( pos == 1 )) && COMPREPLY=($(compgen -W "$templates" -- "$cur"))
}
complete -F _create_latex create_latex

# build_tex [watch|open|clean]
complete -W "watch open clean --help" build_tex
