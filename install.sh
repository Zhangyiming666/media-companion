#!/bin/sh
# Link only. No downloads, permission changes, or replacement of existing skills.
set -eu
src=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
case "${1:-both}" in
  claude) set -- "$HOME/.claude/skills" ;;
  codex) set -- "$HOME/.agents/skills" ;;
  both) set -- "$HOME/.claude/skills" "$HOME/.agents/skills" ;;
  *) echo 'Usage: sh install.sh [claude|codex|both]' >&2; exit 2 ;;
esac
for parent do
  dest=$parent/media-companion
  if [ -L "$dest" ] || [ -e "$dest" ]; then
    if [ "$(CDPATH='' cd -- "$dest" 2>/dev/null && pwd -P)" != "$src" ]; then
      echo "Already exists, leaving untouched: $dest" >&2
      exit 1
    fi
  fi
done
for parent do
  mkdir -p "$parent"
  dest=$parent/media-companion
  if [ ! -e "$dest" ]; then ln -s "$src" "$dest"; fi
  printf '%s -> %s\n' "$dest" "$src"
done
