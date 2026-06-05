# style.md — Visual Style System

Authoring reference for color, typography, texture. All hexes are Excalidraw open-color exact values (`colors.ts`). **Iron rule: stroke and fill are ALWAYS the same hue — dark stroke (shade idx4) + light fill (shade idx1).** Default stroke `#1e1e1e`, default fill `transparent`.

## 1. SEMANTIC COLOR SYSTEM

Pick a role, copy the stroke/fill pair. Color encodes MEANING, never decoration. Keep one role = one hue across the whole diagram set.

| Role | Hue | strokeColor (idx4) | backgroundColor (idx1) |
|---|---|---|---|
| primary / data flow / input | blue | `#1971c2` | `#a5d8ff` |
| processing / success / compute | green | `#2f9e44` | `#b2f2bb` |
| storage / trigger / external / pending | orange | `#e8590c` | `#ffd8a8` |
| output / error / critical / alert | red | `#e03131` | `#ffc9c9` |
| AI / LLM / special / transform | violet | `#6741d9` | `#d0bfff` |
| decision / note / planning | yellow | `#f08c00` | `#ffec99` |
| classification / router / info | cyan | `#0c8599` | `#99e9f2` |
| queue / cache / memory | teal | `#099268` | `#96f2d7` |
| analytics / metrics | grape | `#9c36b5` | `#eebefa` |
| secondary / annotation / zone / structure | gray | `#868e96` | `#f1f3f5` |
| neutral default (most shapes) | black | `#1e1e1e` | `transparent` |

Notes:
- Default shape = `#1e1e1e` stroke + `transparent` fill. Reach for a hue only when it carries a role.
- `fill` requires BOTH `backgroundColor` AND `fillStyle:"solid"` — set both or the fill is invisible.
- Filled shape text: use `#1e1e1e` (dark stroke text on light fill reads fine). White text only on dark fills.
- Actors/users: blue ellipse, often lighter fill `#e7f5ff` (blue idx0).

## 2. FULL 12-HUE × 5-SHADE TABLE (extended range)

Use only when 11 roles above aren't enough (e.g. 6+ data series, gradients). **Pairing stays idx4 stroke + idx1 fill.** Mid shades idx2–3 are for accents/markers ONLY, never as a primary fill (too saturated, low text contrast).

| hue | [0] bg-faint | [1] FILL | [2] accent | [3] accent-dk | [4] STROKE |
|---|---|---|---|---|---|
| gray | #f8f9fa | #e9ecef | #ced4da | #868e96 | #343a40 |
| red | #fff5f5 | #ffc9c9 | #ff8787 | #fa5252 | #e03131 |
| pink | #fff0f6 | #fcc2d7 | #f783ac | #e64980 | #c2255c |
| grape | #f8f0fc | #eebefa | #da77f2 | #be4bdb | #9c36b5 |
| violet | #f3f0ff | #d0bfff | #9775fa | #7950f2 | #6741d9 |
| blue | #e7f5ff | #a5d8ff | #4dabf7 | #228be6 | #1971c2 |
| cyan | #e3fafc | #99e9f2 | #3bc9db | #15aabf | #0c8599 |
| teal | #e6fcf5 | #96f2d7 | #38d9a9 | #12b886 | #099268 |
| green | #ebfbee | #b2f2bb | #69db7c | #40c057 | #2f9e44 |
| yellow | #fff9db | #ffec99 | #ffd43b | #fab005 | #f08c00 |
| orange | #fff4e6 | #ffd8a8 | #ffa94d | #fd7e14 | #e8590c |
| bronze | #f8f1ee | #eaddd7 | #d2bab0 | #a18072 | #846358 |

- idx0 = ultra-faint zone backgrounds (combine with `opacity:25-35`).
- Canvas background options: `#ffffff` (default), `#f8f9fa`, `#f5faff`, `#fffce8`, `#fdf8f6`.

## 3. CLOUD-VENDOR PALETTES (architecture diagrams)

Brand-true bg/stroke pairs. Use these only for cloud-architecture diagrams; otherwise use §1.

**AWS:** Compute `#ff9900`/`#cc7a00` · Storage `#3f8624`/`#2d6119` · Database `#3b48cc`/`#2d3899` · Networking/Analytics `#8c4fff`/`#6b3dcc` · Security `#dd344c`/`#b12a3d` · ML `#01a88d`/`#017d69`
**Azure:** Compute/DB `#0078d4`/`#005a9e` · Storage/AI `#50e6ff`/`#3cb5cc` · Networking `#773adc`/`#5a2ca8` · Security `#ff8c00`/`#cc7000`
**GCP:** Compute `#4285f4`/`#3367d6` · Storage `#34a853`/`#2d8e47` · Database `#ea4335`/`#c53929` · Networking `#fbbc04`/`#d99e04` · AI/ML `#9334e6`/`#7627b8`
**Kubernetes:** Pod/Service/Deployment `#326ce5`/`#2756b8` · Config/Secret `#7f8c8d`/`#626d6e` · Ingress `#00d4aa`/`#00a888` · Namespace `#f0f0f0`/`#c0c0c0` (dashed)

Cloud-brand fills are saturated → set shape text `#ffffff`, or keep the brand color as STROKE only with a pale §1 fill (e.g. AWS box = `#a5d8ff` fill + `#cc7a00` stroke) for better text legibility.

## 4. COLOR DISCIPLINE (60-30-10)

- **60% neutral**: white canvas + the single primary hue of the flow.
- **30% structure**: gray zones, gray annotations, black default shapes.
- **10% accent**: the focal node / the error / the key result — the brightest, most-saturated color, restricted to ≤10% of elements. Contrast through scarcity: if everything is colored, nothing stands out.
- **One primary hue per flow.** A pipeline is blue end-to-end; branches/exceptions get a second hue. **Never rainbow** (do not give every box its own color).
- **Color encodes meaning.** When a diagram uses >3 semantic colors, add a tiny LEGEND (small swatches + labels, top-right or bottom-left) so the encoding is decodable.
- Arrow color: default `#1e1e1e`; optionally tint an arrow to its destination's role hue to trace a flow.

## 5. CONTRAST & ACCESSIBILITY

- Dark text on light fills; `#ffffff` text on dark fills. Target WCAG ≥4.5:1; verify in the rendered PNG.
- **Min grey on white = `#757575`.** NEVER lighter (`#b0b0b0`, `#999`, `#ced4da`) for text on white — illegible at scale.
- For colored TEXT on a light fill, drop a shade darker than the fill's pair: use `#15803d` not `#69db7c`, `#2563eb`/`#1971c2` not `#4dabf7`. White text needs a genuinely dark fill.
- **Never encode meaning by hue alone** — reinforce with shape, position, label, or line style (colorblind + greyscale-print safe).
- **NO emoji** — they do not render in Excalidraw fonts. Use shapes/markers instead.

## 6. TYPOGRAPHY SYSTEM

Four levels. `fontSize` in px; `MIN 14`, never below.

| Level | fontSize | fontFamily | color | notes |
|---|---|---|---|---|
| Title | 36 (hero) / 28 | 7 Lilita One (display) or 5 | `#1e1e1e` or dark blue `#1971c2` | free-floating, top of canvas |
| Section / heading | 20 | 5 Excalifont or 6 Nunito | `#1e1e1e` | zone labels, group headers |
| Body / label | 16 (std), 20 (emphasis) | 5 (default) | `#1e1e1e` / role hue | shape labels, edge labels |
| Annotation / caption | 14 | 5 or 6 | grey `#868e96` (or `#757575` min) | asides, footnotes, units |

**fontFamily semantics** (integer):
- **5 Excalifont** = DEFAULT hand-drawn (`lineHeight 1.25`). Use for almost everything.
- **7 Lilita One** = bold DISPLAY titles (`lineHeight 1.15`).
- **6 Nunito** = clean sans for crisp labels/legends (`lineHeight 1.25`).
- **8 Comic Shanns** (or **3** Cascadia) = monospace for code/JSON/IDs (`lineHeight 1.25`/`1.2`).
- Keep ONE body font across a diagram. Mix only to mark a different register (code vs prose).
- Renderer fallback (local PNG): 5/6/7 → Virgil, 8 → JetBrainsMono (close enough; final look on excalidraw.com is correct).

Rules:
- **A 28px title needs no box** — free-floating text outranks any container at that size.
- Free-floating text hierarchy by color: title dark (`#1e1e1e`/`#1971c2`), body `#1e1e1e`, annotation grey `#868e96`. Prefer free text + size/color over boxing everything.
- Default to free-floating text; box only when grouping, focal, or arrow-receiving. Target <30% of text inside containers.
- `textAlign:"center"` for shape labels; default `"left"` for paragraphs. Bound text renders at literal x/y (no auto-center) — compute centering or use the `textbox` helper.

## 7. TEXTURE & WEIGHT

**roughness** — pick ONE per diagram, never mix:
- `0` (architect) = polished/technical/reference diagrams.
- `1` (artist, DEFAULT) = brainstorm/explainer/whiteboard feel.
- `2` (cartoonist) = rarely; very loose sketch only.

**strokeWidth** hierarchy (default `2`):
- `1` (thin) = fine/secondary lines, zone borders, annotation connectors, dense detail.
- `2` (bold) = DEFAULT for all normal shapes and arrows.
- `4` (extraBold) = emphasis ONLY — the hero shape or one critical path. Do NOT make every border heavy; weight signals importance through scarcity.

**strokeStyle** as a semantic channel:
- `solid` = sync flow / primary structure.
- `dashed` = async / optional / weak / return edges / ZONE borders.
- `dotted` = reference / annotation linkage / "same entity over time".

**opacity** (0–100, default 100) for depth/layering:
- `25–35` = translucent ZONE rectangles (grouping backgrounds; lowest z-order, dashed grey or faint idx0 fill).
- `30–50` = highlight/overlay washes, inline note banners over content.
- `100` = all foreground shapes, text, arrows. Never fade primary content.

**Zone recipe** (group 3+ elements; local renderer drops `type:"frame"`, so fake it): rectangle, `roundness:{type:3}`, faint fill (idx0/idx1) `opacity:30`, grey `strokeColor:"#868e96"`, `strokeStyle:"dashed"`, `strokeWidth:1`, ~20px padding (+30px top). Add a free-floating uppercase label at top-left, fontSize 14–16, grey. Place FIRST in the array (back of z-order).

## 8. QUICK SNIPPETS

```json
// primary blue node (filled)
{"type":"rectangle","x":100,"y":100,"width":200,"height":80,"roundness":{"type":3},
 "strokeColor":"#1971c2","backgroundColor":"#a5d8ff","fillStyle":"solid"}
```
```json
// dashed grouping zone (back of z-order, translucent)
{"type":"rectangle","x":60,"y":60,"width":520,"height":300,"roundness":{"type":3},
 "strokeColor":"#868e96","backgroundColor":"#f1f3f5","fillStyle":"solid",
 "strokeStyle":"dashed","strokeWidth":1,"opacity":30}
```
```json
// free-floating title (no box) + grey annotation
{"type":"text","x":200,"y":24,"text":"Pipeline Overview","fontSize":28,"fontFamily":7,"strokeColor":"#1e1e1e"}
{"type":"text","x":200,"y":60,"text":"events/sec, p99 latency","fontSize":14,"fontFamily":5,"strokeColor":"#868e96"}
```
