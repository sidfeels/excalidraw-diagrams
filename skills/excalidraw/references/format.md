# .excalidraw FILE FORMAT — authoring reference

Target = current excalidraw.com web format (schema `version: 2`). Author TERSE near-raw JSON: emit only fields that differ from `restore()` defaults. `restore()` runs on every load (web + this skill's renderer-prep) and fills everything else. Strict JSON only: no comments, no trailing commas, no `NaN`/`Infinity`.

## 1. FILE WRAPPER

```json
{"type":"excalidraw","version":2,"source":"https://excalidraw.com",
 "elements":[],"appState":{"viewBackgroundColor":"#ffffff","gridSize":20},"files":{}}
```
- `type` MUST be exactly `"excalidraw"` (validity check). `version` is the SCHEMA version `2` (NOT per-element counters). `source` any string.
- `files` is `{}` unless images are present (see §9 of CAPABILITY-SURVEY for image dict shape).
- Recommended `appState`: `{"viewBackgroundColor":"#ffffff","gridSize":20}`. Optional: `"gridModeEnabled":true`, `"theme":"light"|"dark"`. Unknown appState keys are ignored on restore — do not pad it.

## 2. TERSE AUTHORING — omit vs require

`restore()` defaults (OMIT these unless changing the value):
| field | default | field | default |
|---|---|---|---|
| `angle` | `0` (RADIANS) | `seed` / `versionNonce` | auto |
| `strokeColor` | `#1e1e1e` | `version` | `1` |
| `backgroundColor` | `transparent` | `index` | auto (array order) |
| `fillStyle` | `solid` | `groupIds` | `[]` |
| `strokeWidth` | `2` | `frameId` | `null` |
| `strokeStyle` | `solid` | `boundElements` | `null` |
| `roughness` | `1` | `roundness` | `null` (sharp) |
| `opacity` | `100` | `updated` | `Date.now()` |
| `isDeleted` | `false` | `link` / `locked` | `null` / `false` |

ALWAYS emit: `id` (unique — required for bindings/containers), `type`, `x`, `y`, `width`, `height`.
NEVER emit (removed/ignored — emitting can corrupt): `baseline` (removed PR#7693), `strokeSharpness`, `boundElementIds`, `font` (legacy `"20px Virgil"`), `validated`. Never emit `selection`/`frame` elements (frame → §5).

Minimal examples (real, copy-paste-able):
```json
{"id":"box1","type":"rectangle","x":100,"y":100,"width":200,"height":80,"roundness":{"type":3}}
{"id":"el1","type":"ellipse","x":100,"y":220,"width":160,"height":100}
{"id":"dia1","type":"diamond","x":340,"y":100,"width":160,"height":80}
{"id":"t1","type":"text","x":120,"y":130,"text":"Hello","fontSize":20,"fontFamily":5}
{"id":"a1","type":"arrow","x":300,"y":140,"width":40,"height":0,"points":[[0,0],[40,0]]}
{"id":"ln1","type":"line","x":100,"y":400,"width":300,"height":0,"points":[[0,0],[300,0]]}
```
Per-type required extras: text→`text`,`fontSize`,`fontFamily`; arrow/line→`points` (≥2, see §4). `originalText` defaults to `text`; only set it when text differs from display (rare).

## 3. BOUND TEXT (text inside a shape)

NO `label` field in raw JSON — `{"label":{"text":"X"}}` renders an EMPTY box (that shorthand is JS-API-only). Use TWO elements, reciprocal both directions:
1. Container lists the text: `"boundElements":[{"type":"text","id":"t1"}]`
2. Text points back: `"containerId":"box1"`, plus `"textAlign":"center"`, `"verticalAlign":"middle"`.

This skill's renderer draws bound text at its LITERAL `x`/`y` (no auto-centering) — you MUST compute position:
```
lines      = text.split("\n").length
textHeight = fontSize * lineHeight * lines        # lineHeight per font, §6 (1.25 default)
x      = container.x + 5                            # BOUND_TEXT_PADDING = 5
y      = container.y + (container.height - textHeight) / 2
width  = container.width - 10
```
Width fit (overflow = #1 bug — container width does NOT auto-grow, height does): `charWidth ≈ fontSize * 0.6`; ensure `longestLineChars * charWidth ≤ width`. Ellipse usable inner width = `(w/2)*√2 - 10` (make ellipses ~40% wider); diamond inner = `w/2 - 10`.
Example:
```json
{"id":"box1","type":"rectangle","x":100,"y":100,"width":200,"height":80,"roundness":{"type":3},"boundElements":[{"type":"text","id":"t1"}]}
{"id":"t1","type":"text","x":105,"y":127,"width":190,"height":25,"text":"API Gateway","fontSize":20,"fontFamily":5,"textAlign":"center","verticalAlign":"middle","containerId":"box1"}
```
PREFER `excal.py textbox <file> <containerId> "text" [--size N] [--font N] [--color HEX]` — it computes y/width/centering correctly and wires both directions. Hand-author only for special cases.

## 4. ARROWS & LINES

- `points` are LocalPoint `[dx,dy]` RELATIVE to the element's `x`/`y`. `points[0]` MUST be `[0,0]`. Straight = 2 points. Multi-segment/curved = ≥3 points.
- `width`/`height` = bounding box of points. Element `x`/`y` = the START point in absolute coords. Absolute endpoint = `(x+dx, y+dy)`.
- This skill's renderer draws the LITERAL points and IGNORES bindings entirely — so author points edge-to-edge with a small gap (≈2-8px) yourself. Box A right edge `(300,140)` → Box B left edge `(460,140)`: `x:300, y:140, points:[[0,0],[160,0]]`.
- Arrowheads: `endArrowhead` defaults to `"arrow"` (omit for default; set `null` for none). `startArrowhead` defaults `null`. Values: `arrow|bar|circle|circle_outline|triangle|triangle_outline|diamond|diamond_outline`. ER: emit `crowfoot_one|crowfoot_many|crowfoot_one_or_many` (auto-normalized to `cardinality_*` by new web, still understood by old).
- Bindings (legacy form, hand-write this): on the arrow `"startBinding":{"elementId":"box1","focus":0,"gap":4}` and `"endBinding":{"elementId":"box2","focus":0,"gap":4}`. `focus` ∈ −1..1 (0=center). MUST also add the arrow to BOTH shapes' `boundElements`: `{"type":"arrow","id":"a1"}`. Bindings keep arrows attached when shapes move on web (renderer ignores them, but points are authored correctly regardless). `line` never binds (restore forces null).
```json
{"id":"a1","type":"arrow","x":300,"y":140,"width":160,"height":0,"points":[[0,0],[160,0]],
 "startBinding":{"elementId":"box1","focus":0,"gap":4},"endBinding":{"elementId":"box2","focus":0,"gap":4}}
```
- ELBOW (orthogonal) recipe: `"elbowed":true, "roughness":0, "roundness":null`, multi-point right-angle `points`. Bind both ends so web re-routes cleanly.
- Arrow LABEL = bound text (§3) with `containerId` = arrow id + arrow's `boundElements`; renders centered on midpoint. Keep ≤~12 chars.
- PREFER `excal.py connect <file> <fromId> <toId> [--label TXT] [--style solid|dashed|dotted] [--color HEX] [--elbow] [--start-head ...] [--end-head ...] [--from-side ...] [--to-side ...]` — authors edge-to-edge points + both-direction bindings automatically. Hand-author only for custom multi-bend routing.

## 5. GROUPS & ZONES (frames are unsupported by the renderer)

- Groups: `"groupIds":["grpA"]` — same string = same group; nested = `["inner","outer"]` (deepest first). No separate group object. Bound text need not share the container's groupIds.
- `type:"frame"` renders NOTHING in this skill's renderer (silently dropped). NEVER use it. Fake it with a ZONE rectangle:
```json
{"id":"zone1","type":"rectangle","x":80,"y":80,"width":420,"height":260,"strokeStyle":"dashed","strokeWidth":1,"strokeColor":"#868e96","backgroundColor":"#f8f9fa","fillStyle":"solid","opacity":30,"roundness":{"type":3}}
{"id":"zlbl1","type":"text","x":92,"y":56,"text":"INGESTION","fontSize":16,"fontFamily":5,"strokeColor":"#868e96"}
```
Zone recipe: dashed, `strokeWidth:1`, grey stroke (`#868e96`), light fill OR `transparent`, `opacity:30` if filled, uppercase label text top-left (slightly above the box), ~20px padding around children (+~30px top). LOWEST z-order (first in array). Nest ≤2 deep.

## 6. STYLING ENUMS

- `fillStyle`: `solid`(default) | `hachure` | `cross-hatch` | `zigzag`. Only matters when `backgroundColor` ≠ transparent. (Renderer draws ALL as solid.)
- `strokeStyle`: `solid`(default) | `dashed` | `dotted`.
- `strokeWidth`: `1` thin | `2` bold (default) | `4` extraBold.
- `roughness`: `0` architect (crisp/technical) | `1` artist (default) | `2` cartoonist. Pick ONE for the whole diagram.
- `roundness`: `null` = sharp; `{"type":3}` = ADAPTIVE (rectangles/cards, radius≈32); `{"type":2}` = PROPORTIONAL (ellipses, lines, round arrows, radius≈0.25·min-dim).
- `opacity`: 0–100 (default 100). Zone fills 20–35; foreground 100.
- `angle`: RADIANS (90°=`1.5708`=`Math.PI/2`). Default 0 — omit.
- Colors: pair DARK stroke (open-color idx4) with LIGHT fill (idx1) same hue, e.g. `#1971c2`+`#a5d8ff`. Full palette → CAPABILITY-SURVEY §4 / colors.md.

fontFamily (integer):
| id | font | use |
|---|---|---|
| 5 | Excalifont | DEFAULT — hand-drawn body/labels |
| 6 | Nunito | clean sans labels |
| 7 | Lilita One | big display titles |
| 8 | Comic Shanns | code/monospace |
| 3 | Cascadia | legacy mono (alt) |
| 1 / 2 | Virgil / Helvetica | deprecated |
Font SIZES (px): 36/28 titles, 20 body (DEFAULT), 16 standard, 14 MINIMUM ever. `lineHeight` (unitless): 5/6/8=`1.25`, 7=`1.15`, 3=`1.2`; default `1.25`. px = `fontSize * lineHeight`.
RENDERER FONT FALLBACK (local PNG only): 5/6/7→Virgil, 8/3→JetBrainsMono. The chosen `fontFamily` integer is preserved in the file and renders correctly on excalidraw.com — local preview just substitutes a bundled face (close enough for layout QA).

## 7. PITFALLS

| pitfall | symptom | fix |
|---|---|---|
| `label` field in raw JSON | empty box, no text | two-element bound text: `boundElements` + `containerId` (§3) |
| one-direction binding | arrow detaches when shape moves | set BOTH: arrow `start/endBinding` AND shape `boundElements` |
| absolute arrow points / `points[0]≠[0,0]` | arrow misplaced/wrong size | points RELATIVE; first `[0,0]`; `x`/`y`=start; w/h=points bbox (§4) |
| duplicate `id` | bindings/containers cross-wire; lint fails | unique namespaced ids (`zone1`,`box1`,`t1`,`a1`); run `excal.py check` |
| emitting `baseline` | corrupt/ignored | never emit (removed) |
| text wider than container | text clipped (width never auto-grows) | budget `chars * fontSize * 0.6`; widen `width`; ellipse +40%; use `excal.py textbox` |
| non-strict JSON | parse failure | no comments, no trailing commas |
| `angle` in degrees | element spins wildly | radians only (90°=1.5708) |
| emoji in text | blank/▯ glyphs | no emoji — canvas fonts lack them; use shapes/labels |
| binding arrows to diamond vertices | visual offset | bind to top/bottom midpoint only, or use a styled rectangle for decisions |
| wrong z-order | labels hidden behind shapes | array order = back→front: zones → shapes → text/arrows last; omit `index` |

## 8. LOCAL RENDERER QUIRKS (this skill's PNG preview)

- `type:"frame"` renders NOTHING → use dashed zone rectangles (§5).
- `fillStyle` `hachure`/`cross-hatch`/`zigzag` render as SOLID → don't author expecting texture; don't loop trying to fix missing hatch.
- Arrows draw their LITERAL `points` (bindings NOT applied / not even parsed) → author points edge-to-edge; a too-short arrow means the points are wrong, fix them.
- Bound text renders at its literal `x`/`y` (no vertical auto-centering) → compute `y` per §3 (or use `excal.py textbox`).
- PNG output only (SVG export is broken).
- `fontFamily` 5/6/7 → Virgil, 8/3 → JetBrainsMono (close enough for layout QA).
- `groupIds`, `frameId`, image data, freedraw, gradients, shadows, text rotation: not rendered.
- Run: `uv run --python 3.12 "<skill_dir>/scripts/excal.py" render <file.excalidraw> [-o out.png] [--scale 2]`. Lint geometry first: `excal.py check <file.excalidraw>`.
