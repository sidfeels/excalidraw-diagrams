# Mermaid → Excalidraw

There is **no headless conversion** in this skill. `@excalidraw/mermaid-to-excalidraw`
runs Mermaid's renderer, which needs a real browser DOM: under Node + jsdom it
crashes on `SVGElement.getBBox()` (jsdom has no SVG layout). Stubbing `getBBox`
forces output but yields wrong widths/heights and overlapping nodes, and the
skeletons still require `convertToExcalidrawElements` from `@excalidraw/excalidraw`
(a heavy browser package) to become real elements. Not worth shipping.

## Preferred: author directly with this skill

Direct authoring beats Mermaid for quality: you control exact x/y/width/height,
colors, fonts, curved arrows, dashed zones, and visual hierarchy. Mermaid's
auto-layout produces generic, cramped boxes. For any diagram where layout matters,
hand-author the `.excalidraw` JSON (see `format.md` / `layout.md`).

Mermaid node-type → skill equivalent:
- `A[Box]` → `rectangle` + centered bound text
- `B{Decision}` → styled `rectangle` (NOT diamond — arrows bind poorly to diamond
  vertices; see decisions guidance) or a `diamond` with arrows on top/bottom mids only
- `C[(Database)]` → cylinder shape or labeled rectangle
- `A --> B` → `arrow`, authored edge-to-edge (use `excal.py connect`)
- `A -->|label| B` → arrow with a separate text label near its midpoint

## Bulk standard flowcharts: paste into excalidraw.com

For a large, layout-insensitive flowchart, let Excalidraw's own converter do it:

1. Open https://excalidraw.com
2. Menu (top-left) → **More tools** → **Mermaid to Excalidraw**
3. Paste the Mermaid `flowchart`/`sequenceDiagram` text → **Insert**
4. (Optional) Save As `.excalidraw`, drop it next to the skill, and refine with
   `excal.py` (render / check / connect / textbox) or by editing the JSON.

This path uses a real browser DOM, so geometry and bound text are correct.
