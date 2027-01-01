-- omnigent-tui's single views in Rex panes and tabs. omnigent-tui is a separate,
-- optional program: without it these actions only say how to get it.
local V = {}

local SHELL = "com.superlogical.terminal.shell"
local HOME_PAGE = "https://github.com/andrew-bierman/omnigent-tui"

V.defaults = {
  tui = "omnigent-tui", -- name or path
  target = "split", -- or "tab"
  side = "right", -- or "left", "below", "above"
  size = 0.5, -- the part of the space a new split gets
  -- A layout is a view, or a split of two layouts in Rex's own format. It opens in a tab
  -- unless it says otherwise.
  layouts = {
    board_beside = { title = "Board Beside This Pane", layout = "board", target = "split", side = "left", size = 0.4, focus = false },
    overview = {
      title = "Overview Tab",
      layout = { split = {
        direction = "horizontal",
        ratio = 0.4,
        before = "sessions",
        after = { split = { direction = "vertical", ratio = 0.6, before = "board", after = "inbox" } },
      } },
    },
  },
}

V.views = { "board", "sessions", "inbox", "workflows", "hosts", "usage", "settings" }

-- Rex's server may have a shorter PATH than a login shell, so look where installers put things.
local FIND = [[PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:$HOME/.local/share/mise/shims:/opt/homebrew/bin:/usr/local/bin"
bin=$(command -v "$1") || exit 127
echo "$bin"; "$bin" --help 2>&1]]

local function find(name)
  local result, err = rex.exec({ "/bin/sh", "-c", FIND, "sh", name }, { timeout = 10 })
  if not result then error(err, 0) end
  if result.code == 127 then
    error("omnigent-tui is not installed. Install it from " .. HOME_PAGE, 0)
  end
  local bin, help = result.stdout:match("^([^\n]+)\n(.*)$")
  if not help or not help:find("inbox", 1, true) then
    error("this omnigent-tui has no single views. Update omnigent-tui: " .. HOME_PAGE, 0)
  end
  return bin
end

local function build(node, bin, extra)
  if type(node) == "string" then
    local command = { bin, node }
    for _, word in ipairs(extra or {}) do command[#command + 1] = word end
    return { block = { flavor = SHELL, label = "omnigent " .. node, options = { command = command, exit = { on_completion = true } } } }
  end
  local s = type(node) == "table" and node.split
  if not s then error("a layout is a view name or { split = { direction, before, after, ratio } }", 0) end
  return { split = { direction = s.direction, ratio = s.ratio, before = build(s.before, bin), after = build(s.after, bin) } }
end

local SIDES = {
  right = { "horizontal", "after" },
  left = { "horizontal", "before" },
  below = { "vertical", "after" },
  above = { "vertical", "before" },
}

local function open(ctx, opts, place, node, extra)
  if not ctx.session_id then error("run this from a Rex session", 0) end
  local target, side, size = place.target or opts.target, place.side or opts.side, place.size or opts.size
  local layout = build(node, find(opts.tui), extra)
  local focus = place.focus ~= false
  local made, err
  if target == "tab" then
    made, err = rex.session.new_window{ session_id = ctx.session_id, window_label = place.label or "omnigent", layout = layout, focus = focus }
  elseif target == "split" then
    local where = SIDES[side] or error("side is right, left, below or above", 0)
    made, err = rex.session.new_split{
      session_id = ctx.session_id,
      anchor_id = ctx.block_id,
      direction = where[1],
      side = where[2],
      ratio = where[2] == "before" and size or 1 - size, -- Rex counts the left or top part
      layout = layout,
      focus = focus,
    }
  else
    error("target is split or tab", 0)
  end
  if not made then error(err, 0) end
  return { block_ids = made.block_ids }
end

local function pick(opts)
  local result, err = rex.exec({ find(opts.tui), "list", "--json" }, { timeout = 15 })
  if not result then error(err, 0) end
  if not result.ok then
    error(result.timed_out and "omnigent-tui list took too long" or result.stderr, 0)
  end
  local items = {}
  for _, s in ipairs(rex.json.decode(result.stdout) or {}) do
    items[#items + 1] = { id = s.id, title = s.title ~= "" and s.title or s.id, subtitle = s.host }
  end
  if #items == 0 then error("there are no sessions", 0) end
  local chosen, why = rex.ui.pick{ title = "Omnigent session", items = items }
  if not chosen and why ~= "cancelled" then
    error("no session picked (" .. tostring(why) .. "); pass one: rex do omnigent_session id=SESSION", 0)
  end
  return chosen
end

function V.setup(given)
  local opts = {}
  for k, v in pairs(V.defaults) do opts[k] = v end
  for k, v in pairs(given or {}) do opts[k] = v end
  local where = { target = "string?", side = "string?" }

  for _, view in ipairs(V.views) do
    local args = { target = where.target, side = where.side }
    if view == "board" then args.project = "string?" end
    rex.action{
      name = "omnigent_" .. view,
      title = "Omnigent: " .. view:sub(1, 1):upper() .. view:sub(2),
      args = args,
      run = function(ctx, a)
        a = a or {}
        return open(ctx, opts, { target = a.target, side = a.side, label = "omnigent " .. view }, view, a.project and { "--project", a.project })
      end,
    }
  end

  rex.action{
    name = "omnigent_session",
    title = "Omnigent: Session Details",
    args = { id = "string?", target = where.target, side = where.side },
    run = function(ctx, a)
      a = a or {}
      a.id = a.id or pick(opts)
      if not a.id then return end
      return open(ctx, opts, { target = a.target, side = a.side, label = "omnigent session" }, "session", { a.id })
    end,
  }

  for name, l in pairs(opts.layouts) do
    rex.action{
      name = "omnigent_layout_" .. name,
      title = "Omnigent: " .. (l.title or name),
      run = function(ctx)
        return open(ctx, opts, { target = l.target or "tab", side = l.side, size = l.size, focus = l.focus, label = l.title }, l.layout)
      end,
    }
  end
end

return V
