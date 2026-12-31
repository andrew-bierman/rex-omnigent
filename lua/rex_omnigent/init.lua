-- rex-omnigent: a Rex tab for every new Omnigent session. The work is done by
-- bin/rex-omnigent, run as a user service; these actions only switch it.
local M = {}

M.version = "0.1.0"

local here = debug.getinfo(1, "S").source:gsub("^@", ""):match("^(.*)/lua/rex_omnigent/init%.lua$")
M.bin = (here or ".") .. "/bin/rex-omnigent"

local function run(verb)
  return function()
    local result, err = rex.exec({ "python3", M.bin, verb }, { timeout = 10 })
    if not result or not result.ok then
      error(err or result.stderr, 0)
    end
    rex.log((result.stdout:gsub("\n$", "")))
  end
end

function M.setup()
  rex.action{ name = "omnigent_tabs_toggle", title = "Omnigent: Toggle Session Tabs", run = run("toggle") }
  rex.action{ name = "omnigent_tabs_on", title = "Omnigent: Session Tabs On", run = run("on") }
  rex.action{ name = "omnigent_tabs_off", title = "Omnigent: Session Tabs Off", run = run("off") }
end

return M
