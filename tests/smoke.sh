#!/usr/bin/env bash
# Exercise the shim against the local Rex server, in a throwaway Rex session.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d "${HOME}/.cache/rex-omnigent-smoke.XXXXXX")
export REX_OMNIGENT_SESSION="rex-omnigent-smoke-$$" REX_OMNIGENT_LOG="$work/log"
rex=${REX_BIN:-$HOME/.local/bin/rex}
t() { python3 "$here/shim/tmux" -S "$work/s.sock" -f /dev/null "$@"; }
cleanup() {
  t kill-server >/dev/null 2>&1 || true
  id=$("$rex" ls --json | python3 -c 'import json,os,sys
print(next((s["session_id"] for s in json.load(sys.stdin)["sessions"] if s["label"]==os.environ["REX_OMNIGENT_SESSION"]), ""))')
  [ -z "$id" ] || "$rex" kill "$id" >/dev/null
  rm -rf "$work"
}
trap cleanup EXIT
expect() { case "$2" in *"$3"*) echo "ok   $1" ;; *) echo "FAIL $1: $2"; exit 1 ;; esac; }

t set-option -g @omnigent-start-dir "$work" ';' new-session -d -s main -x 100 -y 30 \
  -c '#{@omnigent-start-dir}' -e FOO=bar 'echo ready $FOO; exec bash --norc -i'
sleep 2
expect "env and start dir" "$(t capture-pane -t main -p)" "ready bar"
t send-keys -l -t main 'echo typed-$((6*7)); pwd'
t send-keys -t main Enter
sleep 1
expect "send-keys" "$(t capture-pane -t main -p -J)" "typed-42"
expect "cwd" "$(t capture-pane -t main -p -J)" "$work"
printf 'echo pasted-$((2+3))' | t load-buffer -b b -
t paste-buffer -p -d -b b -t main
t send-keys -t main Enter
sleep 1
expect "paste" "$(t capture-pane -t main -p)" "pasted-5"
expect "size" "$(t display-message -p -t main '#{window_width}x#{window_height} #{pane_dead}')" "100x30 0"
t resize-window -t main -x 90 -y 26
expect "resize" "$(t display-message -p -t main '#{window_width}x#{window_height}')" "90x26"
t send-keys -t main 'exit 3' Enter
sleep 1
expect "exit status" "$(t list-panes -t main -F '#{pane_dead} #{pane_dead_status}')" "1 3"
t kill-session -t main
if t has-session -t main 2>/dev/null; then echo "FAIL kill-session"; exit 1; fi
echo "ok   kill-session"
