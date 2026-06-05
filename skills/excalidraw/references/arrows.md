# Arrows & Connections

Everything about edges. Local PNG renderer draws arrows from **literal `points` only** — bindings are ignored at render time, so author exact edge-to-edge geometry. Bindings still matter: excalidraw.com re-routes bound arrows on edit (fine, expected). Prefer `scripts/excal.py connect` — it computes points + both-direction bindings for you (see §8).

## 1. Anatomy
`points` are `[dx,dy]` **relative to the arrow's `x,y`**; `points[0]` MUST be `[0,0]`. Absolute endpoint = `(x+points[i][0], y+points[i][1])`. `width`/`height` = bbox of points: `width=max|dx|`, `height=max|dy|`. Omit `seed/version/versionNonce/updated/index/angle`.
- **Straight** = 2 points: `{"type":"arrow","x":300,"y":150,"points":[[0,0],[200,0]]}` (A@right(300,150)→B@left(500,150)).
- **Orthogonal multi-point** = H/V segments only (each leg axis-aligned): `"points":[[0,0],[120,0],[120,80]]` (right 120, then down 80). Sharp by default; add `"roundness":{"type":2}` for soft bends.
- **Elbow** = `"elbowed":true` + `"roughness":0` + `"roundness":null` (all three, or it curves). Auto-orthogonal on web; locally renders the literal points so still author them.
```json
{"type":"arrow","elbowed":true,"roughness":0,"roundness":null,
 "x":590,"y":290,"points":[[0,0],[0,110]],"endArrowhead":"arrow"}
```
`startArrowhead:null`, `endArrowhead:"arrow"` are defaults (omit `endArrowhead` → still `"arrow"`; set `null` explicitly for none).

## 2. Edge-point formulas (gap 4–8px standoff)
Compute exit/entry on each shape's perimeter toward the OTHER shape's center, then pull both points `GAP` px back along the connecting line (8px is the helper default; 4–6 also fine). Enter/leave **perpendicular** to the edge (use a midpoint, not a corner).
- **Rectangle** side midpoints: top `(x+w/2, y)`, bottom `(x+w/2, y+h)`, left `(x, y+h/2)`, right `(x+w, y+h/2)`. For an arbitrary angle, ray-cast from center `c=(x+w/2,y+h/2)`: with `tanA=tan(atan2(dy,dx))`, if `|tanA*w/2| ≤ h/2` hit left/right `x=c.x±w/2`, else top/bottom `y=c.y±h/2`.
- **Ellipse** parametric (`a=w/2,b=h/2`, `angle=atan2(dy,dx)`): `(cx + a·cos(angle), cy + b·sin(angle))`.
- **Diamond** edge `scale = 1/(|dx|/(w/2) + |dy|/(h/2))`, point `= (cx+dx·scale, cy+dy·scale)`. **CAVEAT:** arrows bind/render poorly to diamond vertices — bind only to **top `(cx,y)` / bottom `(cx,y+h)` midpoints**, or (preferred) use a styled rectangle for decisions and color-code instead.

## 3. Bindings (web-side; ignored by local renderer)
Both ends get `{"elementId","focus","gap"}`; BOTH shapes list the arrow in `boundElements`. `focus` = perpendicular offset ratio `−1..1` (0=center), `gap` = px standoff.
```json
"startBinding":{"elementId":"a","focus":0,"gap":4},
"endBinding":{"elementId":"b","focus":0,"gap":4}
```
On source `a` AND target `b`: `"boundElements":[{"type":"arrow","id":"<arrowId>"}]` (plus any `{"type":"text",...}`). One-sided refs → dragging won't move the arrow on web. Typo'd `elementId` → binding silently nulled.
- **Parallel arrows between the SAME pair:** spread `focus` to fan them apart: outer pair `−0.4`/`+0.4`, center `0`. Keep BOTH ends bound — set inverted focus on the two ends (e.g. start `+0.4`, end `−0.4`) so each endpoint stays attached while the line separates (focus-spread beats pixel offsets and unbinding).
- **Multiple arrows from ONE edge** to different targets: stagger exit positions along the edge. For arrow `i` of `N`: `pct = 0.2 + 0.6*i/(N-1)`. Bottom/top edge → `x = sx + sw*pct`; left/right edge → `y = sy + sh*pct`. (N=2→20%,80%; N=3→20%,50%,80%; N=5→20/35/50/65/80%.)
- Master/web also supports `fixedPoint:[rx,ry]` + `mode:"orbit"` (top `[0.5,0]`, right `[1,0.5]`, bottom `[0.5,1]`, left `[0,0.5]`); use `0.5001` not `0.5` to dodge a float-equality bug. Legacy `{elementId,focus,gap}` is simpler and fully accepted — prefer it for hand-authoring.

## 4. Labels
Bound text on an arrow: add a `text` element with `containerId=<arrowId>`, and register it in the arrow's `boundElements:[{"type":"text","id":"<textId>"}]`. Web centers it on the midpoint; **local renderer does NOT auto-position** — set the text `x,y` at the arrow midpoint yourself.
- Keep ≤12 chars; `fontSize:16` (or `14` min). Compute midpoint `x = arrow.x + width/2`, `y = arrow.y + height/2` (for L-shapes, place on the longest segment's mid).
- Crossing a busy area: give the label a white plate — either `backgroundColor:"#ffffff"` + `fillStyle:"solid"` on the bound text, or draw a small white rect behind it (earlier in array). Alternative: free-standing grey text (`#868e96`) near the midpoint, no container.

## 5. Arrowhead semantics
Emit `crowfoot_*` for ER (auto-normalized to `cardinality_*` by new web, still renders on old). `cardinality_exactly_one/zero_or_one/zero_or_many` have NO legacy fallback (current web only).
| `endArrowhead` | Meaning |
|---|---|
| `arrow` | generic flow (DEFAULT) |
| `triangle` | strong/typed flow; `triangle_outline` = UML inheritance/"is-a" |
| `bar` | terminator / hard stop / boundary |
| `circle` (`circle_outline`) | connection point / port (`dot` is legacy→`circle`) |
| `diamond` / `diamond_outline` | UML composition (filled) / aggregation (hollow) |
| `crowfoot_one` / `crowfoot_many` / `crowfoot_one_or_many` | ER cardinality (compat alias) |

## 6. Style semantics
`strokeStyle`: **solid** = sync / primary call / strong dependency; **dashed** = async / return / weak / "implies"; **dotted** = reference / optional / data-peek. `strokeWidth:2` default; `1` for secondary. Pick ONE color convention per diagram: arrow hue follows the **flow's meaning** (e.g. blue=data, red=error) OR the **destination shape's hue** — never mix both in one diagram. Default `strokeColor:"#1e1e1e"` when uncolored.

## 7. Routing rules
1. **Orthogonal-first**: H/V legs, **max 2 bends** (0 is best). Diagonals only for genuinely free space.
2. **Never** route through a shape or a label — go via empty alleys / gutters between rows & columns.
3. **Minimize crossings**: reorder NODES first (barycenter: place each node near the average position of its neighbors). If a crossing is unavoidable, make it **near-perpendicular** (~90°), never shallow/parallel-overlapping.
4. **Perpendicular ports**: leave/enter at an edge midpoint or quarter, square to the edge.
5. **Feedback / return edges**: make them **dashed** and route **around the outside** of the cluster, not back through it.
6. Pick port sides by direction of travel (target right-of-source → source `right`→target `left`).

Common patterns (`w=|dx|`, `h=|dy|`): down `[[0,0],[0,h]]`; right `[[0,0],[w,0]]`; L right-then-down `[[0,0],[w,0],[w,h]]`; L down-then-right `[[0,0],[0,h],[w,h]]`; S around obstacle `[[0,0],[0,h1],[w,h1],[w,h2]]`; U-turn callback `[[0,0],[c,0],[c,-h],[dx,-h]]` (clearance `c≈50`).

## 8. excal.py connect / textbox vs hand-authoring
Use the helper for any bound arrow between two existing shapes — it computes edge points (§2), the gap, relative `points`, AND both-direction bindings + `boundElements`:
```
uv run --python 3.12 "<skill_dir>/scripts/excal.py" connect <file> <fromId> <toId> \
  [--label "TXT"] [--style solid|dashed|dotted] [--color HEX] [--elbow] \
  [--start-head none|arrow|bar|circle|triangle|diamond|crowfoot_one|crowfoot_many] [--end-head ...] \
  [--from-side auto|top|bottom|left|right] [--to-side ...]
```
`--elbow` sets `elbowed:true`+`roughness:0`+`roundness:null`. `--from-side/--to-side auto` picks ports by relative position; override to force routing. For a centered label on a SHAPE (not an arrow): `excal.py textbox <file> <containerId> "text" [--size N] [--font N] [--color HEX]`. Run `excal.py check <file>` after to catch floating endpoints / overlaps / broken refs.
**Hand-author instead** when: many parallel arrows needing manual focus-spread (§3), multi-bend S/U routes around obstacles, or precise stagger from one edge — author the `points` directly, then add bindings for web round-tripping.

## 9. Local renderer note
The vendored PNG renderer parses **only** `points`/`x`/`y` — `startBinding`/`endBinding` are NOT read, bound-text is only horizontally centered, and arrow labels are NOT auto-placed. So: every arrow's geometry must be authored edge-to-edge with a small visible gap, and every label's `x,y` precomputed. A too-short or misaimed arrow IS visible in the PNG — fix by editing `points`. On excalidraw.com the same JSON snaps bound arrows to edges and centers labels; minor web re-routing on edit is expected and fine.
