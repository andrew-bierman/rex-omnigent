# Rex as Omnigent's terminal backend

Based on Omnigent 0.27.0 and Rex 1.0.1.

## How Omnigent uses tmux

| Area | tmux use |
| --- | --- |
| Launch | one `tmux -S <private socket> -f /dev/null` call chaining `set-option`, `set-hook` and `new-session` (`inner/terminal.py`); start directory passed as the format `#{@omnigent-start-dir}` |
| Input | `send-keys` (literal, names, hex), `load-buffer` + `paste-buffer`, `copy-mode -q` |
| Screen | `capture-pane` (polled about every second), `display-message` and `list-panes` formats; the claude bridge matches screen text |
| Resize | `resize-window` |
| Web terminal | a control-mode client (`-C attach`): `%output`, `send-keys -H`, `refresh-client -C` (`terminals/control_bridge.py`) |
| CLI attach | `attach` to the local socket, WebSocket when the runner is remote |
| Teardown | `kill-session`, `kill-server` |
| Remote hosts | tmux always runs on the runner's machine; the server only proxies frames |

`terminals/registry.py` and `TerminalInstance` are the central path, but each native harness bridge also runs tmux itself (about 30 call sites in claude's, 12 to 17 in most others). The socket path and target are the contract between them.

No extension point replaces the backend: `extensions/api.py` is UI only and `claude_launcher` only rewrites the claude command.

## Choice: a tmux shim, no fork changes

| | Shim on `PATH` (chosen) | Backend seam in a fork |
| --- | --- | --- |
| Omnigent diff | none | new `terminals/backend.py`, plus every bridge's private `_run_tmux` |
| Covers bypasses | all | only the ones ported |
| Upgrades | breaks if Omnigent uses a new tmux feature | rebase conflicts in many files |

If the shim ever needs help from Omnigent, the smallest fork change is one `OMNIGENT_TMUX_BIN` variable read where tmux is resolved, so the host daemon's `PATH` need not be touched. The fork is unchanged today.

## Verified by the spike

With a private server and `claude-native`: launch, first message, follow-up through the API, typing directly in the Rex terminal (recorded by Omnigent), web terminal WebSocket (initial screen, resize, input, streamed reply), `omni resume` attach, and session delete closing the Rex terminal. The shim alone (no Omnigent) was also run on a second machine, macOS.

## Gaps

### Rex

| Gap | Effect | Way out |
| --- | --- | --- |
| `rex block stream` is not implemented, and `rex.data.terminal.v1` has no public wire spec | streaming goes through `rex-attach`, which renders: it switches to the alternate screen, turns wrap off and emits graphics queries, so the web terminal has no scrollback | a raw passthrough mode in `rex-attach` (rex-tui already speaks the protocol) |
| one CLI process per API call | 53 to 131 ms per shim call against 3 ms for tmux, with polling every second per agent | a small per-user helper holding one connection, or batching |
| block options are saved with the terminal | the environment is passed in a one-shot 0600 file instead; the command line is still saved | none needed now |
| terminal size follows the owning client | a Rex app viewer and the web viewer take the size from each other | decide who wins |
| server restart restores terminals by re-running their command | the one-shot file is gone, so the restored terminal fails | detect it and close |
| `rex-attach` missing on the Macs, `rex` not on `PATH` on the Mac mini | no web or CLI attach there | install them |

### Shim

- Only `claude-native` has been run. Codex, cursor, devin, hermes, kimi, kiro, goose, qwen and antigravity have not.
- `set-hook`, `wait-for` (start on attach), `display-popup` (cost popups), the status bar with the session link, clipboard forwarding and `list-clients` do nothing.
- History size is reported as 0, and only the common key names are mapped.
- Sandboxed terminals are untested.

## Effort and risk

| Step | Rough size |
| --- | --- |
| Raw mode in `rex-attach`, use it from control mode | small |
| Persistent connection to cut call overhead | medium |
| Name Rex terminals after Omnigent sessions, survive server restart, size ownership | small each |
| Run each other harness and fix what it needs | medium, and needs a sign-in per harness |
| Package (Amber pin, host service `PATH`) on each machine | small |

Main risks:

1. **Compatibility surface.** An Omnigent upgrade can use a tmux feature the shim lacks. The log names it, and a contract test per upgrade would catch it before rollout.
2. **Screen matching.** Harness bridges read screen text. Rex's rendering matched for claude; others are unproven.
3. **Blast radius.** A shim bug stops every native agent on that host. Keep it opt-in per host, and keep tmux installed to switch back by restarting the daemon without the shim.
4. **Latency and CPU** with many agents, until the overhead is fixed.
