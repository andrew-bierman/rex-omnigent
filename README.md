# rex-omnigent

A [Rex](https://www.superlogical.com/rex) tab for every new [Omnigent](https://github.com/omnigent-ai/omnigent) session, on any of your Omnigent hosts.

Each tab runs `omni resume <id>`, so it shows the agent's own terminal and you can type into it. Tabs open in a Rex session named `omnigent` and never take focus.

## Install

Run it on **one** machine, the one whose Rex you look at. It needs Rex, Omnigent 0.27.0 already pointed at your server (`omni config set --global server=URL`), that machine joined as a host, [omnigent-tui](https://github.com/andrew-bierman/omnigent-tui) 0.9.1 or newer, Python 3 and systemd.

With [Amber](https://github.com/rawnly/amber), add to your plugin list:

```lua
{ "andrew-bierman/rex-omnigent", main = "rex_omnigent", version = "v0.1.0" },
```

then start the watcher once:

```sh
~/.local/share/rex/plugins/andrew-bierman/rex-omnigent/bin/rex-omnigent enable
```

Run `enable` again after an upgrade. `disable` removes the service.

## Turning it off

Use the Rex action "Omnigent: Session Tabs Off" (after `rex config reload`), or the script, which is not put on `PATH`:

```sh
tool=~/.local/share/rex/plugins/andrew-bierman/rex-omnigent/bin/rex-omnigent
$tool off
$tool on
$tool status
```

Sessions started while it is off do not get a tab later. No keys are bound.

## What it does

| Case | Result |
| --- | --- |
| First start | Existing sessions get no tab |
| New session, any host | One tab, once its runner is online |
| You close a tab | The agent keeps running; the tab does not come back |
| Watcher or machine restarts | No duplicate tabs |
| Session stopped, deleted or archived | Its tab closes |
| Session first seen more than 10 minutes after creation | No tab |

A tab only ever joins a session whose runner is online. `omni resume` on an offline session would restart it on this machine, so the tab exits instead.

## Settings

Environment variables for the service: `REX_OMNIGENT_SERVER` (default: Omnigent's configured server), `REX_OMNIGENT_TABS` (Rex session name, default `omnigent`), `REX_OMNIGENT_INTERVAL` (seconds, default 5).

## Limits

- Linux only as a service. `rex-omnigent run` itself has no Linux dependency.
- A server that needs a password or OIDC login is not supported; identity from `tailscale serve` or a local single-user server is.
- Sessions you start from a terminal get a tab too.

Running Omnigent's harnesses inside Rex instead of tmux is a separate thing; an early spike of it is on the `spike/tmux-shim` branch.

## Develop

`python3 -B tests/test_watch.py`
