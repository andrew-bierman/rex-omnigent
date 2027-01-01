# rex-omnigent

A [Rex](https://www.superlogical.com/rex) tab for every new [Omnigent](https://github.com/omnigent-ai/omnigent) session, on any of your Omnigent hosts.

Each tab runs `omni resume <id>`, so it shows the agent's own terminal and you can type into it. Tabs open in a Rex session named `omnigent` and never take focus.

## This or omnigent-tui?

- **rex-omnigent** is a Rex plugin: every new session gets its own tab by itself.
- **[omnigent-tui](https://github.com/andrew-bierman/omnigent-tui)** is an app you look at: sessions, boards, inbox and hosts, in any terminal. With both, its views also [open in Rex panes](#single-views-in-a-pane).

Neither needs the other.

## Install

Run it on **one** machine, the one whose Rex you look at. It needs Rex, Omnigent 0.27.0 already pointed at your server (`omni config set --global server=URL`), that machine joined as a host, Python 3 and systemd.

With [Amber](https://github.com/rawnly/amber), add to your plugin list:

```lua
{ "andrew-bierman/rex-omnigent", main = "rex_omnigent", version = "v0.2.0" },
```

then install it and start the watcher once:

```sh
rex config reload
~/.local/share/rex/amber/bin/amber install   # just `amber install` with Homebrew
~/.local/share/rex/plugins/andrew-bierman/rex-omnigent/bin/rex-omnigent enable
```

If your server needs a login, sign in once on this machine with `omni login URL`. Omnigent's host renews that login while it runs, where the server allows it; when it has expired, the service's log says to sign in again.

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
| A session stops and later comes back, for example after a restart | Its tab closes, then opens again |
| Watcher or machine restarts | No duplicate tabs |
| Session stopped for a minute, deleted or archived | Its tab closes |
| Session first seen more than 10 minutes after creation | No tab |

A tab only ever joins a session whose runner is online. `omni resume` on an offline session would restart it on this machine, so the tab exits instead.

## Single views in a pane

With [omnigent-tui](https://github.com/andrew-bierman/omnigent-tui) installed, these Rex actions open one of its views beside the focused pane. Without it they say how to get it. No keys are bound.

| Action | `rex do` name |
| --- | --- |
| Omnigent: Board | `omnigent_board` (`project=NAME`) |
| Omnigent: Sessions, Inbox, Workflows, Hosts, Usage, Settings | `omnigent_sessions`, `omnigent_inbox`, `omnigent_workflows`, `omnigent_hosts`, `omnigent_usage`, `omnigent_settings` |
| Omnigent: Session Details | `omnigent_session` (`id=SESSION`, or pick one) |
| Omnigent: Board Beside This Pane | `omnigent_layout_board_beside` |
| Omnigent: Overview Tab (sessions, board and inbox) | `omnigent_layout_overview` |

Views also take `target=split` or `tab`, and `side=right`, `left`, `below` or `above`. Defaults and your own layouts go in the plugin's `opts`; a layout is a view name or a split in Rex's own format. Giving `layouts` replaces the two above:

```lua
{ "andrew-bierman/rex-omnigent", main = "rex_omnigent", version = "v0.2.0", opts = {
  target = "split", side = "right", size = 0.5, tui = "omnigent-tui",
  layouts = {
    triage = { title = "Triage", layout = { split = {
      direction = "vertical", ratio = 0.3, before = "inbox", after = "board",
    } } },
  },
} },
```

## Settings

Environment variables for the service, kept by `enable` when they are set as you run it: `REX_OMNIGENT_SERVER` (default: Omnigent's configured server), `REX_OMNIGENT_TABS` (Rex session name, default `omnigent`), `REX_OMNIGENT_INTERVAL` (seconds, default 5), and Omnigent's own `OMNIGENT_DATA_DIR` and `OMNIGENT_CONFIG_HOME`.

## Limits

- Linux only as a service. `rex-omnigent run` itself has no Linux dependency.
- Databricks logins are not supported. Password and OIDC logins through `omni login` are, as are `tailscale serve` and a local single-user server.
- Sessions you start from a terminal get a tab too.

Running Omnigent's harnesses inside Rex instead of tmux is a separate thing; an early spike of it is on the `spike/tmux-shim` branch.

## Develop

`python3 -B tests/test_watch.py`
