# patterns.md — Visual Pattern & Layout Library (anti-generic-boxes engine)

Diagrams ARGUE, don't DISPLAY. The shape must BE the meaning. **Isomorphism test:** strip all text — does structure alone convey the concept? If no, redesign. **Variety rule:** each major concept uses a DIFFERENT pattern from the table below. No uniform card grids.

Coords below are relative formulas. `B=20` grid. Z-order = array order: zones first → shapes → text/arrows last. Omit `index`/`seed`/`angle`/`updated`.

---

## 1. Concept → Pattern map (pick by what the concept DOES)

| Concept does… | Pattern | Geometry recipe |
|---|---|---|
| one→many | **fan-out** | hub at (hx,hy); N targets at fixed x=hx+260, y = hy + (i-(N-1)/2)*120; one arrow per target |
| many→one | **funnel/convergence** | N sources stacked left, single sink right; arrows all end at sink left-edge midpoint (vary `focus` per arrow to spread) |
| hierarchy/nesting | **tree (lines+free text)** | trunk vertical `line`; horizontal branch `line`s; labels are free text, NO boxes (see §2) |
| repeats/loops | **cycle** | 3-4 shapes on a ring (§5 hub angles); arrows shape→shape; last arrow returns to first |
| in→process→out | **assembly line** | 3 stages same y, x = 100 + i*250; chaos dots in → HERO process box → ordered out |
| "many of these" | **offset stack** | 3 copies, each +8x/+4y, opacity 100→60→30 (back drawn first). SHOWS plurality |
| same thing over time | **version copies** | identical shapes spaced +180x, linked by DOTTED arrows; label each "v1/v2/v3" |
| intersection/overlap | **translucent ellipses** | 2 ellipses, 2nd x = 1st_x + w*0.55, both `opacity:40`, distinct fills; overlap = the point |
| sequence of events | **timeline** | one `line` + dot markers + free text (§2) |
| stacked planes | **layers** | rounded rects, each +14y down, +8x, growing fill darkness; label right of each |
| client↔server | **columns + lifelines** | 2-3 vertical `line` lifelines (top label box), horizontal arrows between at increasing y |
| compare A vs B | **side-by-side** | two parallel sub-layouts, mirror geometry, contrasting fills |
| phase boundary | **gap/break** | dashed vertical `line` divider + ≥120px whitespace between groups |

Compact recipes:

**fan-out** (hub `h` → 3 targets):
```
h: rect 180x90 @(80,260)
t0: ellipse 120x60 @(340,160)  t1: @(340,260)  t2: @(340,360)
3 arrows: each x=270,y=center, points edge-to-edge to target left edge
```
**offset stack** ("N shards"):
```
{rect 140x80 @(208,144) opacity:30}{@(204,140) opacity:60}{@(200,136) opacity:100, +bound text}
```
**timeline** (4 events, horizontal):
```
line @(100,300) points:[[0,0],[600,0]] strokeWidth:2
dots: ellipse 16x16 @(100+i*200, 292) fill #1e1e1e   (i=0..3)
free text @(88+i*200, 250) above each dot; optional 12px grey detail @ y=320
```

---

## 2. Lines-as-structure (when lines beat boxes)

Use `type:"line"` (NOT arrow) as the scaffold. Lines + free text reads cleaner than boxes + bound text for: **timelines, trees, dividers, axes, flow spines.**
- **Timeline:** spine line + 16px dot markers + free text labels (no containers).
- **Tree:** trunk vertical line + branch horizontal lines; every node label is free text. Org charts, file trees, taxonomies.
- **Divider:** `strokeStyle:"dashed"` strokeWidth:1 grey `#868e96` line between sections.
- **Axis:** two lines (x,y) from a shared origin; tick dots; free-text axis labels. Never put quantities in boxes.
- **Flow spine:** one thick central line; elements hang off it, instead of box→box chains.

---

## 3. Show-don't-tell mandates (SHOW structure, don't label it)

For any concept ask: "how do I SHOW this, not name it?" 3 worked micro-recipes:

**Queue** = 3 small rects riding inside one long rect:
```
{rect 320x60 @(100,100) bg transparent}                         ← container
{rect 60x40 @(112,110)}{rect 60x40 @(184,110)}{rect 60x40 @(256,110)}  ← items, fill #a5d8ff
```
**Shard / partition** = one rect split by interior lines:
```
{rect 240x80 @(100,100)}
line @(180,100) points:[[0,0],[0,80]]   line @(260,100) points:[[0,0],[0,80]]   ← 3 shards
```
**Stream** = dashed arrow with small squares riding it:
```
arrow @(100,200) points:[[0,0],[400,0]] strokeStyle:"dashed"
{rect 14x14 @(160,193)}{rect 14x14 @(260,193)}{rect 14x14 @(360,193)}  ← packets on the wire
```
Also: "many"→offset stack; "persists across time"→dotted links; "mask/region"→overlapping silhouette; "internals"→mini-boxes+mini-arrows inside a frame-zone.

---

## 4. Size tiers (exact px) — exactly ONE focal point

| Tier | Size | Count | Rule |
|---|---|---|---|
| **HERO** | ~300×150 | exactly 1 | the one thing the diagram is about; ≥200px empty isolation around it |
| **PRIMARY** | ~180×90 | few | main flow nodes |
| **SECONDARY** | ~120×60 | many | supporting nodes |
| **marker** | 16–20 | as needed | timeline dots, bullets, connection nodes |

Whitespace = importance. Hierarchy comes from scale + isolation, NOT opacity (keep shapes `opacity:100`; reserve opacity for offset stacks/translucent overlap only). Bigger + more alone = more important. Never make everything HERO-sized.

---

## 5. Layout archetypes (relative coordinate math, not magic absolutes)

Let `S0=(x0,y0)` origin, `COL=240`, `ROW=140`, gap ≥ 2× intra-group gap.

- **Vertical flow** (T→B hierarchy/decision): node_i.y = y0 + i*ROW; share x for a clean column. Arrows point down.
- **Horizontal pipeline** (L→R sequence): node_i.x = x0 + i*COL; share y. Arrows point right.
- **Hub-and-spoke** (radial): spoke_i at `x = cx + R*cos(2π·i/n)`, `y = cy + R*sin(2π·i/n)`, R≈220. Arrows hub↔spoke.
- **Layered architecture** (rank rows): one row per layer (users/edge/app/data/external), rank_y = y0 + rank*ROW; columns within a row evenly: x = x0 + (i - (k-1)/2)*COL.
- **C4 context map**: central system HERO; external actors/systems as SECONDARY ellipses ringed around it (hub-and-spoke); each link labeled with the relationship verb ("reads", "calls").

**Sugiyama mental algorithm (kills crossings):**
1. **Rank** each node = # hops from entry. 2. **Same rank → same row** (T→B) or **same column** (L→R) — share the cross-axis coord exactly. 3. **Barycenter ordering:** within a rank, order nodes by the average position of their neighbors in the adjacent rank; iterate ~2× to minimize crossings. 4. **Feedback edges** (going backward against flow): make `strokeStyle:"dashed"` and route OUTSIDE the node block (extra waypoint in the `points` array around the side). Pick ONE primary axis per view — never mix.

---

## 6. Container discipline (default = FREE-FLOATING text)

Target: **<30% of text elements inside containers.** Typography (size+color) makes hierarchy without boxes; a 28px title needs no rectangle.

**Container test** (per boxed element): "would this work as free-floating text?" If yes, remove the box. Add a container ONLY when it: is a section focal point, groups multiple elements, must receive an arrow, or the shape itself carries meaning (decision, database, etc.).

Annotation patterns:
- **Asterisk jargon:** `term*` then a smaller 12–14px grey `#868e96` line below: `*one-line plain-words gloss`. One line, two max.
- **Evidence artifact panel:** dark rect `#1e293b` + green mono text `#2f9e44`, fontFamily 8, with REAL code/JSON/event-names (not "Event 1", not "data"). Proves accuracy and teaches.
```
{rect 360x120 @(x,y) bg #1e293b strokeColor #1e293b}
{text @(x+16,y+16) "RUN_STARTED\nSTATE_DELTA\nA2UI_UPDATE" fontSize:14 fontFamily:8 color #2f9e44}
```

---

## 7. Zones (group via enclosure — strongest grouping cue)

Local renderer drops `type:"frame"` (renders NOTHING) → fake frames with dashed zone rects. Enclosure beats spacing/proximity. **Max nesting depth = 2.**

Recipe (zone around children, drawn FIRST = lowest z-order):
```
zone rect: x = min(child.x)-20, y = min(child.y)-30,        ← +30 top for the title
           w = max(child.x+child.w) - zone.x + 20,
           h = max(child.y+child.h) - zone.y + 20
           strokeColor #868e96, strokeStyle "dashed", strokeWidth 1, bg #f8f9fa, roughness 0
zone label: text @(zone.x+15, zone.y+8), UPPERCASE, fontSize:14, color #868e96
```
20px padding all sides, +30px top for the label. Children drawn after (higher z).

---

## 8. Anti-patterns (do NOT do)

- **Uniform box grid** — equal-size cards in rows = displaying, not arguing. Vary shape+size per concept.
- **Rainbow** — every box a different hue. Pick ONE primary color per flow; grey for secondary. ≤10% bright accent.
- **Crossing spaghetti** — arrows crossing arrows / through shapes. Apply Sugiyama (§5); route around obstacles with waypoints.
- **Text walls in boxes** — paragraphs stuffed in rectangles. Use free text + asterisk annotations; <30% containered.
- **Mixed roughness/fonts** — `roughness` and `fontFamily` must be uniform across the whole diagram (0 + family 5 default).
- **Floating unanchored labels** — every label must clearly own a nearby element/dot/line. No ambiguous orphans.
- **Axis mixing** — don't combine L→R and T→B flows in one view; pick one primary axis.
- **Bare `type:"frame"`** — renders nothing locally; use the §7 dashed zone instead.
- **Diamond vertex binding** — arrows bind poorly to diamonds; bind top/bottom midpoints only, or use a styled rect for decisions.
