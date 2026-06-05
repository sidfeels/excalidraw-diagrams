# Decomposition — big / complex subjects

How to handle a subject too large for one clean canvas. Default for big systems: MULTIPLE small `.excalidraw` files (C4-style linked views), NOT one mega-canvas. This is the differentiator — every other tool either crams one scene or pans a camera.

## 1. Complexity check (DO THIS BEFORE DRAWING)

Estimate the diagram. It is COMPLEX if ANY of these is true:
- would need **> 12 major elements** (boxes/cylinders/actors, not counting arrows/labels/zones), OR
- contains **multiple interconnected subsystems** (e.g. auth + billing + data pipeline), OR
- is naturally shown at **multiple zoom levels** (whole-system map AND one part's internals).

If COMPLEX → STOP and ask the user with `AskUserQuestion`. Do not silently produce a kitchen-sink diagram. Exact template:

> **question**: "This system is large (<N> subsystems / ~<M> elements). How should I scope the diagram(s)?"
> **header**: "Scope"
> **options**:
> - **(A) Single overview** — one high-level diagram: what talks to what, no internals. *One file, fast.*
> - **(B) One component** — pick the subsystem you care about, drawn in full detail. *One file, deep.*
> - **(C) Overview + per-component** *(recommended for big systems)* — a context/overview file PLUS one detail file per subsystem, names kept consistent for traceability. *Several files.*

If the user names a specific subsystem up front ("diagram the auth flow"), skip the question → that is (B).

## 2. C4-style ladder (the default decomposition)

Use C4 zoom levels as the splitting ladder. Each box at level N "opens up" into a level-N+1 file. **SKIP L4 (code).**

| Level | Shows | Typical count | Audience |
|-------|-------|---------------|----------|
| **L1 Context** | the system as ONE box + actors (users) + external systems it talks to | 1 system + 3-8 around it | everyone |
| **L2 Container** | deployable units inside the system (web app, API, worker, DB, cache, queue) + how they talk | 4-10 containers | architects |
| **L3 Component** | internals of ONE container (modules/handlers/classes) + its immediate neighbors | 5-15 inside | devs of that part |

**Traceability rule (critical): names are IDENTICAL across levels.** A box `Payments API` at L2 is the file/title `Payments API` at L3, and its internal pieces are `payments-*`. Never rename across views. Every file carries a TITLE + one-line subtitle (see §4).

Map the user's answer:
- (A) → L1 (or L2 if they want deployables) — one file.
- (B) → L3 for the chosen container — one file.
- (C) → L1 or L2 overview + one L3 file per container that has internals worth showing.

## 3. Element caps per view (exceeding = split signal)

Hard target **~15-20 elements per view** (shapes + zones + key labels; arrows are cheap). Per diagram type:

| Type | Comfortable | Hard cap |
|------|-------------|----------|
| Flowchart | 5-10 nodes | 15 |
| ER / data model | 3-8 entities | 12 |
| Mind map | 4-6 branches | 8 |
| Architecture / container | 4-10 boxes | ~20 total |

If you blow the cap mid-build, that IS the signal to split into another file — go back to §1/§2, don't shrink fonts below 14 or cram. One diagram should answer ONE question / show ≤ 1-2 flows.

## 4. Multi-file conventions

- **Folder**: put all files in `excalidraw/` (or `docs/diagrams/` if that dir already exists). Create with `mkdir -p`.
- **Names** = `<system>` or `<view>` + role, lowercase-hyphen:
  - `<system>-overview.excalidraw` (L1/L2 map)
  - `<component>-detail.excalidraw` (L3, e.g. `auth-detail.excalidraw`, `payments-detail.excalidraw`)
  - C4-explicit alt: `<system>-context.excalidraw`, `<system>-container.excalidraw`.
- **Sibling PNG**: each file renders to `<same-name>.png` right beside it (the helper's default `-o`).
- **Per-file header** (top-left, above content):
  - Title: text, fontSize **28-36**, fontFamily **7** (Lilita One) for display or **6** (Nunito) for clean.
  - Subtitle: one grey line directly under it — fontSize **16**, fontFamily **6**, `strokeColor:"#868e96"`. E.g. `"L2 · how the services talk"`.
- **Cross-file pointers**: every overview box that has its own detail file gets a small grey annotation near it pointing to the file — text fontSize **14**, color `#868e96`, e.g. `"→ see auth-detail"`. This is the human-readable equivalent of a C4 drill-down link.

```json
{ "type":"text","x":40,"y":40,"text":"Payments API","fontSize":32,"fontFamily":7,"strokeColor":"#1e1e1e" }
{ "type":"text","x":40,"y":84,"text":"L3 · request handling internals","fontSize":16,"fontFamily":6,"strokeColor":"#868e96" }
```

## 5. Section-by-section build (WITHIN one large view)

Even a single in-cap view is built incrementally — never emit the whole file in one giant pass (output-token limits + harder debugging). Order:

1. **Wrapper + background zones FIRST.** Write the `{type:"excalidraw",...}` shell and all dashed grey zone rectangles (one per subsystem/phase) as the lowest z-order elements. Zones substitute for frames — `type:"frame"` renders nothing locally. Zone style: `strokeColor:"#adb5bd"`, `strokeStyle:"dashed"`, `strokeWidth:1`, `backgroundColor:"transparent"` (or fillStyle solid light tint), rounded, uppercase title text top-left. Enclosure depth ≤ 2.
2. **One section per `Edit`.** Fill each zone's shapes + text in its own Edit call. Append later sections; do not rewrite earlier ones.
3. **Namespace ids per section** to avoid collisions: `auth-box`, `auth-db`, `auth-arrow-1`; `billing-box`, `billing-q1`. Cross-section arrows reference both namespaced ids and must appear in each endpoint's `boundElements`.
4. **Check + render after EACH major section** so errors are local:
   `uv run --python 3.12 "<skill_dir>/scripts/excal.py" check excalidraw/<file>.excalidraw`
   `uv run --python 3.12 "<skill_dir>/scripts/excal.py" render excalidraw/<file>.excalidraw`
5. **Full loop at the end**: render whole view → view PNG → fix overlaps/spaghetti/overflow → re-render (2-4 passes).

For path (C) with many files, generating each detail file in a forked subagent keeps the orchestrator context lean — but the overview file should be built in the main context so you can keep iterating on it.

## 6. Level-of-detail rules (what to include at each zoom)

- **Overview (L1/L2)**: show **WHAT talks to WHAT** and the primary flow. NO internals — no functions, no table columns, no per-request steps. If you're tempted to draw inside a box, that content belongs in that box's detail file.
- **Detail (L3)**: show **one subsystem's internals in full** + its **immediate neighbors as context anchors at the edges**. A context anchor = the neighbor box drawn but de-emphasised:
  - `opacity: 50`, `strokeStyle:"dashed"`, neutral grey stroke `#868e96`, placed at the canvas edge, NOT elaborated inside.
  - Same name as in the overview (traceability). Arrows from internals cross into the anchor to show the boundary.

```json
{ "type":"rectangle","id":"auth-ctx-db","x":900,"y":200,"width":160,"height":80,
  "strokeColor":"#868e96","strokeStyle":"dashed","backgroundColor":"transparent","opacity":50 }
```

This makes each detail file self-contained yet clearly hung off the overview.

## 7. When NOT to decompose (keep it ONE file, skip the question)

Decompose only when warranted. Stay single-file and do NOT ask if ANY holds:
- **≤ 12 major elements** and it fits one view cleanly within the §3 caps.
- **Single linear flow** (one pipeline / one sequence / one decision chain) — splitting would break the through-line.
- User asked for a **"quick sketch" / "rough" / "simple"** diagram — honor the request, one file, no scope question.

When single-file but with multiple groups, still use background zones (§5.1) as visual "rooms" rather than separate files.
