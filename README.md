# rex-omnigent

Run [Omnigent](https://github.com/omnigent-ai/omnigent)'s native harnesses in [Rex](https://www.superlogical.com/rex) terminals instead of tmux, so every agent is a Rex terminal you can open, watch and type into from any Rex client.

**Status: spike.** Verified with `claude-native` on Omnigent 0.27.0 and Rex 1.0.1. Do not point your real Omnigent host at it yet. See [docs/DESIGN.md](docs/DESIGN.md) for what is missing.

## How it works

Omnigent has no terminal-backend plugin point, but it reaches tmux only as a `tmux` command on `PATH`, against a private socket. `shim/tmux` is that command, backed by Rex. Omnigent itself is unchanged.

- Each Omnigent terminal is one Rex terminal in the Rex session `omnigent`.
- The web terminal and CLI attach are served through [`rex-attach`](https://github.com/andrew-bierman/rex-tui).

## Try it

Use a private Omnigent server and data directory, so your real one is not involved:

```sh
export OMNIGENT_DATA_DIR=$HOME/.cache/rex-omnigent/priv/data
export OMNIGENT_CONFIG_HOME=$HOME/.cache/rex-omnigent/priv/config
omni server --port 6799 --no-open                                   # pane 1
PATH="$PWD/shim:$PATH" omni host --server http://127.0.0.1:6799     # pane 2
```

Put the shim on the host daemon's `PATH` only. Never install it as your `tmux`.

Requires `rex` and `rex-attach` in `~/.local/bin` (override with `REX_BIN`, `REX_ATTACH_BIN`), and Python 3.

## Test

`tests/smoke.sh` runs the shim against your local Rex server in a throwaway session and removes it afterwards. It does not need Omnigent.

The shim logs each call to `~/.cache/rex-omnigent/shim.log`; a line with `UNSUPPORTED` names a tmux command it ignored.
