-- pandoc Lua filter: tables -> xltabular, inline code -> \texttt

local map = { ["\\"] = "\\textbackslash{}", ["&"] = "\\&", ["%"] = "\\%", ["$"] = "\\$",
  ["#"] = "\\#", ["_"] = "\\_", ["{"] = "\\{", ["}"] = "\\}", ["~"] = "\\textasciitilde{}", ["^"] = "\\textasciicircum{}" }
local function esc(s)
  return (s:gsub("[\\&%%$#_{}~^]", map))
end

function Code(el)
  local t = esc(el.text)
  -- allow line breaks in long identifiers
  t = t:gsub("\\_", "\\_\\allowbreak{}")
  t = t:gsub("([/.,(])", "%1\\allowbreak{}")
  t = t:gsub("::", "::\\allowbreak{}")
  return pandoc.RawInline("latex", "\\texttt{" .. t .. "}")
end

local function render(blocks)
  local doc = pandoc.Pandoc(blocks)
  doc = doc:walk({ Code = Code })
  local s = pandoc.write(doc, "latex", { wrap_text = "none" })
  s = s:gsub("%s+$", ""):gsub("\n\n", " \\newline ")
  return s
end

local function plain_len(blocks)
  return utf8.len(pandoc.utils.stringify(blocks)) or 0
end

function Table(tbl)
  local rows = {}
  for _, r in ipairs(tbl.head.rows) do table.insert(rows, { head = true, cells = r.cells }) end
  for _, b in ipairs(tbl.bodies) do
    for _, r in ipairs(b.body) do table.insert(rows, { head = false, cells = r.cells }) end
  end
  local ncol = #tbl.colspecs
  local maxlen, sumlen, maxword = {}, {}, {}
  for c = 1, ncol do maxlen[c] = 0; sumlen[c] = 0; maxword[c] = 0 end
  for _, r in ipairs(rows) do
    for c, cell in ipairs(r.cells) do
      local l = plain_len(cell.contents)
      if l > maxlen[c] then maxlen[c] = l end
      sumlen[c] = sumlen[c] + l
      for w in pandoc.utils.stringify(cell.contents):gmatch("%S+") do
        local wl = utf8.len(w) or #w
        if wl > maxword[c] then maxword[c] = wl end
      end
    end
  end
  -- narrow columns as l, the rest as weighted X columns
  local spec, xcols, weights, total = {}, {}, {}, 0
  for c = 1, ncol do
    if maxlen[c] <= 14 then
      spec[c] = "l"
    else
      local w = math.max(math.sqrt(sumlen[c] / #rows + 1), maxword[c] / 3)
      weights[c] = w; total = total + w; table.insert(xcols, c)
    end
  end
  if #xcols == 0 then
    -- all short: make last column X so the table fills the line
    weights[ncol] = 1; total = 1; xcols = { ncol }
  end
  for _, c in ipairs(xcols) do
    local h = weights[c] / total * #xcols
    spec[c] = string.format(">{\\raggedright\\arraybackslash\\hsize=%.2f\\hsize}X", h)
  end
  local function row_tex(r)
    local cells = {}
    for c = 1, ncol do
      local cell = r.cells[c]
      local s = cell and render(cell.contents) or ""
      if r.head and s ~= "" then s = "\\textbf{" .. s .. "}" end
      cells[c] = s
    end
    return table.concat(cells, " & ") .. " \\\\"
  end
  local caption = render(tbl.caption.long)
  local out = {}
  table.insert(out, "\\begingroup\\small")
  table.insert(out, "\\begin{xltabular}{\\textwidth}{" .. table.concat(spec, " ") .. "}")
  if caption ~= "" then table.insert(out, "\\caption{" .. caption .. "}\\\\") end
  local head, body = {}, {}
  for _, r in ipairs(rows) do
    if r.head then table.insert(head, row_tex(r)) else table.insert(body, row_tex(r)) end
  end
  table.insert(out, "\\toprule")
  for _, h in ipairs(head) do table.insert(out, h) end
  table.insert(out, "\\midrule\n\\endfirsthead")
  table.insert(out, "\\multicolumn{" .. ncol .. "}{l}{\\footnotesize\\emph{Fortsetzung}}\\\\\n\\toprule")
  for _, h in ipairs(head) do table.insert(out, h) end
  table.insert(out, "\\midrule\n\\endhead")
  table.insert(out, "\\bottomrule\n\\endlastfoot")
  for _, b in ipairs(body) do table.insert(out, b) end
  table.insert(out, "\\end{xltabular}")
  table.insert(out, "\\endgroup")
  return pandoc.RawBlock("latex", table.concat(out, "\n"))
end
