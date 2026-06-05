# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10.0.0", "pycairo>=1.24.0", "rough>=1.5", "cryptography>=42.0"]
# ///
"""
excal.py — single helper CLI for the excalidraw skill.

Subcommands:
  render   <file> [-o OUT.png] [--scale 2.0]   render to PNG via vendored renderer
  check    <file> [--strict]                   geometric lint (pure stdlib)
  connect  <file> <fromId> <toId> [...]        author edge-to-edge bound arrow
  textbox  <file> <containerId> "text" [...]   add centered bound text to a shape
  share    <file>                              upload encrypted, print excalidraw.com link

Authoring is terse near-raw JSON. This tool writes/reads .excalidraw scene files.
"""

import argparse
import copy
import json
import math
import os
import sys
import tempfile
import urllib.request
import urllib.error
import zlib
from pathlib import Path

# ---------------------------------------------------------------------------
# Vendored renderer import (only needed for `render`)
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent / "vendor"))


# ---------------------------------------------------------------------------
# Scene IO
# ---------------------------------------------------------------------------
def load_scene(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_scene(path: Path, scene: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(scene, f, indent=2, ensure_ascii=False)
        f.write("\n")


def elements_of(scene: dict) -> list:
    return scene.get("elements", []) or []


def live_elements(scene: dict) -> list:
    """Non-deleted elements."""
    return [e for e in elements_of(scene) if not e.get("isDeleted", False)]


def find_element(scene: dict, el_id: str):
    for e in elements_of(scene):
        if e.get("id") == el_id:
            return e
    return None


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def elem_bbox(e: dict):
    """Axis-aligned bbox (minx, miny, maxx, maxy) for a shape or arrow/line."""
    t = e.get("type")
    x = e.get("x", 0.0)
    y = e.get("y", 0.0)
    if t in ("arrow", "line") and e.get("points"):
        xs = [x + p[0] for p in e["points"]]
        ys = [y + p[1] for p in e["points"]]
        return (min(xs), min(ys), max(xs), max(ys))
    w = e.get("width", 0.0)
    h = e.get("height", 0.0)
    return (x, y, x + w, y + h)


def shape_center(e: dict):
    x = e.get("x", 0.0)
    y = e.get("y", 0.0)
    return (x + e.get("width", 0.0) / 2.0, y + e.get("height", 0.0) / 2.0)


def dist_point_to_bbox(px, py, bbox):
    minx, miny, maxx, maxy = bbox
    dx = max(minx - px, 0.0, px - maxx)
    dy = max(miny - py, 0.0, py - maxy)
    return math.hypot(dx, dy)


SHAPE_TYPES = ("rectangle", "ellipse", "diamond", "image", "embeddable")


# ---------------------------------------------------------------------------
# Perimeter math (ported) — point on a shape's edge toward a target point.
# Returns absolute (x, y). `gap` standoff applied outward toward target.
# ---------------------------------------------------------------------------
def _rect_edge_point(e, tx, ty, side, gap):
    x, y = e.get("x", 0.0), e.get("y", 0.0)
    w, h = e.get("width", 0.0), e.get("height", 0.0)
    cx, cy = x + w / 2.0, y + h / 2.0
    if side == "auto":
        # choose side by angle of (target - center) vs rectangle aspect
        ang = math.atan2(ty - cy, tx - cx)
        # half extents
        hw, hh = w / 2.0, h / 2.0
        # determine which edge the ray hits first
        if hw == 0 or hh == 0:
            side = "right"
        else:
            tan = math.tan(ang)
            # ray dx,dy
            dx = math.cos(ang)
            dy = math.sin(ang)
            # parametric t to each edge, pick smallest positive
            candidates = []
            if dx > 1e-9:
                candidates.append((hw / dx, "right"))
            elif dx < -1e-9:
                candidates.append((-hw / dx, "left"))
            if dy > 1e-9:
                candidates.append((hh / dy, "bottom"))
            elif dy < -1e-9:
                candidates.append((-hh / dy, "top"))
            side = min(candidates, key=lambda c: c[0])[1] if candidates else "right"
    if side == "top":
        return (cx, y - gap)
    if side == "bottom":
        return (cx, y + h + gap)
    if side == "left":
        return (x - gap, cy)
    # right
    return (x + w + gap, cy)


def _ellipse_edge_point(e, tx, ty, side, gap):
    x, y = e.get("x", 0.0), e.get("y", 0.0)
    w, h = e.get("width", 0.0), e.get("height", 0.0)
    cx, cy = x + w / 2.0, y + h / 2.0
    rx, ry = w / 2.0, h / 2.0
    if side in ("top", "bottom", "left", "right"):
        if side == "top":
            return (cx, cy - ry - gap)
        if side == "bottom":
            return (cx, cy + ry + gap)
        if side == "left":
            return (cx - rx - gap, cy)
        return (cx + rx + gap, cy)
    # auto: point on radius toward target center
    dx = tx - cx
    dy = ty - cy
    ang = math.atan2(dy, dx)
    ex = cx + (rx + gap) * math.cos(ang)
    ey = cy + (ry + gap) * math.sin(ang)
    return (ex, ey)


def _diamond_edge_point(e, tx, ty, side, gap):
    # arrows bind poorly to diamond vertices -> prefer top/bottom midpoints;
    # left/right vertices allowed. Vertices: top,right,bottom,left.
    x, y = e.get("x", 0.0), e.get("y", 0.0)
    w, h = e.get("width", 0.0), e.get("height", 0.0)
    cx, cy = x + w / 2.0, y + h / 2.0
    verts = {
        "top": (cx, y),
        "right": (x + w, cy),
        "bottom": (cx, y + h),
        "left": (x, cy),
    }
    if side in verts:
        chosen = side
    else:
        # auto: prefer vertical (top/bottom) per skill guidance; pick by sign of dy,
        # fall back to left/right only when target is strongly horizontal.
        dx = tx - cx
        dy = ty - cy
        if abs(dy) >= abs(dx):
            chosen = "bottom" if dy >= 0 else "top"
        else:
            chosen = "right" if dx >= 0 else "left"
    vx, vy = verts[chosen]
    # apply gap outward from center through the vertex
    ddx = vx - cx
    ddy = vy - cy
    norm = math.hypot(ddx, ddy)
    if norm < 1e-9:
        return (vx, vy)
    return (vx + gap * ddx / norm, vy + gap * ddy / norm)


def edge_point(e: dict, tx: float, ty: float, side: str, gap: float):
    """Absolute point on element e's perimeter toward (tx,ty)."""
    t = e.get("type")
    if t == "ellipse":
        return _ellipse_edge_point(e, tx, ty, side, gap)
    if t == "diamond":
        return _diamond_edge_point(e, tx, ty, side, gap)
    # rectangle / image / embeddable / frame -> rectangular perimeter
    return _rect_edge_point(e, tx, ty, side, gap)


# ---------------------------------------------------------------------------
# Text measurement (matches check + container fitting; charWidth = size*0.6)
# ---------------------------------------------------------------------------
def wrap_text(text: str, max_width: float, font_size: int):
    """Greedy word-wrap honoring explicit newlines. charWidth = size*0.6.

    Returns list of lines.
    """
    char_w = font_size * 0.6
    max_chars = max(1, int(max_width / char_w)) if max_width > 0 else 1
    out_lines = []
    for raw_line in text.split("\n"):
        words = raw_line.split(" ")
        cur = ""
        for word in words:
            candidate = word if not cur else cur + " " + word
            if len(candidate) <= max_chars or not cur:
                # hard-break a single word longer than max_chars
                if not cur and len(word) > max_chars:
                    chunk = word
                    while len(chunk) > max_chars:
                        out_lines.append(chunk[:max_chars])
                        chunk = chunk[max_chars:]
                    cur = chunk
                else:
                    cur = candidate
            else:
                out_lines.append(cur)
                cur = word
        out_lines.append(cur)
    return out_lines if out_lines else [""]


def text_dims(lines, font_size: int, line_height: float = 1.25):
    char_w = font_size * 0.6
    width = max((len(ln) for ln in lines), default=0) * char_w
    height = len(lines) * font_size * line_height
    return width, height


# ===========================================================================
# render
# ===========================================================================
RENDER_FONT_MAP = {
    1: 1,   # Virgil
    2: 2,   # Helvetica -> Virgil fallback in renderer table
    3: 3,   # Cascadia/code -> JetBrainsMono
    4: 1,
    5: 1,   # Excalifont  -> Virgil
    6: 1,   # Nunito      -> Virgil
    7: 1,   # Lilita One  -> Virgil
    8: 3,   # Comic Shanns/code -> JetBrainsMono
    9: 1,
    10: 1,
}


def normalize_scene_for_renderer(scene: dict) -> dict:
    """Deep-copy + adapt the scene for the vendored renderer. Never mutates
    the input scene.

    - Remap fontFamily so the renderer (families 1/2/3) shows the closest
      available face.
    - Inject a white background rect behind text bound to an ARROW (the web
      editor masks the line behind arrow labels; the local renderer draws
      literal z-order, which would strike the label through)."""
    out = copy.deepcopy(scene)
    elements = out.get("elements", []) or []
    by_id = {e.get("id"): e for e in elements}
    rebuilt = []
    for e in elements:
        if e.get("type") == "text":
            ff = e.get("fontFamily", 1)
            e["fontFamily"] = RENDER_FONT_MAP.get(ff, 1)
            container = by_id.get(e.get("containerId"))
            if container is not None and container.get("type") == "arrow":
                rebuilt.append({
                    "id": f"{e.get('id', 'label')}-render-bg",
                    "type": "rectangle",
                    "x": e.get("x", 0) - 4,
                    "y": e.get("y", 0) - 2,
                    "width": e.get("width", 0) + 8,
                    "height": e.get("height", 0) + 4,
                    "strokeColor": "#ffffff",
                    "backgroundColor": "#ffffff",
                    "fillStyle": "solid",
                    "strokeWidth": 1,
                    "roughness": 0,
                    "opacity": 100,
                })
        rebuilt.append(e)
    out["elements"] = rebuilt
    return out


def cmd_render(args):
    in_path = Path(args.file)
    if not in_path.exists():
        print(f"Error: file not found: {in_path}", file=sys.stderr)
        return 1
    out_path = Path(args.output) if args.output else in_path.with_suffix(".png")

    scene = load_scene(in_path)
    normalized = normalize_scene_for_renderer(scene)

    # Write normalized scene to a temp file; renderer.load() reads from a path.
    from excalidraw.renderer import ExcalidrawRenderer  # noqa: E402

    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".excalidraw", delete=False, encoding="utf-8"
    )
    try:
        json.dump(normalized, tmp, ensure_ascii=False)
        tmp.flush()
        tmp.close()
        renderer = ExcalidrawRenderer(scale=args.scale)
        renderer.load(Path(tmp.name))
        renderer.render_to_png(out_path)
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass

    print(f"Rendered: {out_path}")
    return 0


# ===========================================================================
# check  (pure stdlib geometric lint)
# ===========================================================================
def cmd_check(args):
    path = Path(args.file)
    if not path.exists():
        print(f"Error: file not found: {path}", file=sys.stderr)
        return 1
    scene = load_scene(path)
    els = elements_of(scene)
    warnings = []

    by_id = {}
    seen_ids = set()
    for e in els:
        eid = e.get("id")
        if eid is None:
            continue
        if eid in seen_ids:
            warnings.append(f"duplicate element id '{eid}'")
        seen_ids.add(eid)
        by_id[eid] = e

    def exists(ref):
        return ref in by_id and not by_id[ref].get("isDeleted", False)

    # --- missing references ---
    for e in els:
        if e.get("isDeleted"):
            continue
        eid = e.get("id")
        cid = e.get("containerId")
        if cid and not exists(cid):
            warnings.append(f"element '{eid}' containerId -> missing id '{cid}'")
        for be in e.get("boundElements") or []:
            bid = be.get("id") if isinstance(be, dict) else None
            if bid and not exists(bid):
                warnings.append(f"element '{eid}' boundElements -> missing id '{bid}'")
        for bk in ("startBinding", "endBinding"):
            b = e.get(bk)
            if b and isinstance(b, dict):
                rid = b.get("elementId")
                if rid and not exists(rid):
                    warnings.append(f"element '{eid}' {bk} -> missing id '{rid}'")

    # --- one-direction bindings ---
    for e in els:
        if e.get("isDeleted"):
            continue
        eid = e.get("id")
        # arrow binds shape but shape.boundElements lacks the arrow
        if e.get("type") in ("arrow", "line"):
            for bk in ("startBinding", "endBinding"):
                b = e.get(bk)
                if b and isinstance(b, dict):
                    rid = b.get("elementId")
                    if rid and exists(rid):
                        shp = by_id[rid]
                        back = shp.get("boundElements") or []
                        ids = {x.get("id") for x in back if isinstance(x, dict)}
                        if eid not in ids:
                            warnings.append(
                                f"one-direction binding: arrow '{eid}' {bk} -> '{rid}' "
                                f"but shape boundElements missing the arrow"
                            )
        # container has bound text via boundElements but text.containerId mismatched
        for be in e.get("boundElements") or []:
            if isinstance(be, dict) and be.get("type") == "text":
                tid = be.get("id")
                if tid and exists(tid):
                    txt = by_id[tid]
                    if txt.get("containerId") != eid:
                        warnings.append(
                            f"one-direction binding: container '{eid}' lists text '{tid}' "
                            f"but text.containerId != container"
                        )
        # text claims a container but container doesn't list it back
        cid = e.get("containerId")
        if e.get("type") == "text" and cid and exists(cid):
            cont = by_id[cid]
            back = cont.get("boundElements") or []
            ids = {x.get("id") for x in back if isinstance(x, dict)}
            if eid not in ids:
                warnings.append(
                    f"one-direction binding: text '{eid}' containerId '{cid}' "
                    f"but container boundElements missing the text back-ref"
                )

    # --- bound text overflow ---
    for e in els:
        if e.get("isDeleted") or e.get("type") != "text":
            continue
        cid = e.get("containerId")
        if not cid or not exists(cid):
            continue
        cont = by_id[cid]
        # arrow/line labels sit at the path midpoint, not inside a box bbox
        if cont.get("type") in ("arrow", "line"):
            continue
        fs = e.get("fontSize", 20)
        text = e.get("text", "") or ""
        lines = text.split("\n")
        max_line = max((len(ln) for ln in lines), default=0)
        est_w = max_line * fs * 0.6
        est_h = len(lines) * fs * 1.25
        cw = cont.get("width", 0.0)
        ch = cont.get("height", 0.0)
        if est_w > cw - 20:
            warnings.append(
                f"text overflow: text '{e.get('id')}' width ~{est_w:.0f} > "
                f"container '{cid}' inner width {cw - 20:.0f}"
            )
        if est_h > ch - 10:
            warnings.append(
                f"text overflow: text '{e.get('id')}' height ~{est_h:.0f} > "
                f"container '{cid}' inner height {ch - 10:.0f}"
            )

    # --- text below 14px ---
    for e in els:
        if e.get("isDeleted") or e.get("type") != "text":
            continue
        fs = e.get("fontSize", 20)
        if fs < 14:
            warnings.append(f"tiny text: text '{e.get('id')}' fontSize {fs} < 14")

    # --- overlapping shapes ---
    shapes = [
        e
        for e in live_elements(scene)
        if e.get("type") in SHAPE_TYPES
    ]
    for i in range(len(shapes)):
        for j in range(i + 1, len(shapes)):
            a, b = shapes[i], shapes[j]
            ga = set(a.get("groupIds") or [])
            gb = set(b.get("groupIds") or [])
            if ga & gb:
                continue
            ax0, ay0, ax1, ay1 = elem_bbox(a)
            bx0, by0, bx1, by1 = elem_bbox(b)
            ix0, iy0 = max(ax0, bx0), max(ay0, by0)
            ix1, iy1 = min(ax1, bx1), min(ay1, by1)
            if ix1 <= ix0 or iy1 <= iy0:
                continue  # no intersection
            inter = (ix1 - ix0) * (iy1 - iy0)
            area_a = max(0.0, (ax1 - ax0) * (ay1 - ay0))
            area_b = max(0.0, (bx1 - bx0) * (by1 - by0))
            smaller = min(area_a, area_b)
            if smaller <= 0:
                continue
            # containment = intentional zone; skip
            a_in_b = ax0 >= bx0 and ay0 >= by0 and ax1 <= bx1 and ay1 <= by1
            b_in_a = bx0 >= ax0 and by0 >= ay0 and bx1 <= ax1 and by1 <= ay1
            if a_in_b or b_in_a:
                continue
            if inter > 0.15 * smaller:
                warnings.append(
                    f"overlap: '{a.get('id')}' and '{b.get('id')}' "
                    f"intersect {100.0 * inter / smaller:.0f}% of smaller shape"
                )

    # --- floating arrow endpoints ---
    shape_bboxes = [
        (e.get("id"), elem_bbox(e))
        for e in live_elements(scene)
        if e.get("type") in SHAPE_TYPES
    ]
    for e in live_elements(scene):
        if e.get("type") != "arrow":
            continue
        pts = e.get("points") or []
        if len(pts) < 2:
            continue
        ex = e.get("x", 0.0)
        ey = e.get("y", 0.0)
        endpoints = [
            ("start", e.get("startBinding"), (ex + pts[0][0], ey + pts[0][1])),
            ("end", e.get("endBinding"), (ex + pts[-1][0], ey + pts[-1][1])),
        ]
        for which, binding, (px, py) in endpoints:
            if binding:  # bound endpoints are fine
                continue
            if not shape_bboxes:
                continue
            nearest = min(dist_point_to_bbox(px, py, bb) for _, bb in shape_bboxes)
            if nearest > 20:
                warnings.append(
                    f"arrow {e.get('id')} {which} floats in space "
                    f"({nearest:.0f}px from nearest shape)"
                )

    # --- stray element (typo coordinates like 5000) ---
    # Use a median centroid + MAD-scaled threshold so a single far outlier does
    # not corrupt the reference (a mean centroid + bbox-diagonal would be
    # dragged toward the outlier and never flag it).
    live = live_elements(scene)
    if len(live) >= 3:
        centers = []
        for e in live:
            x0, y0, x1, y1 = elem_bbox(e)
            centers.append(((x0 + x1) / 2.0, (y0 + y1) / 2.0))

        def median(vals):
            s = sorted(vals)
            n = len(s)
            mid = n // 2
            return s[mid] if n % 2 else (s[mid - 1] + s[mid]) / 2.0

        mcx = median([c[0] for c in centers])
        mcy = median([c[1] for c in centers])
        dists = [math.hypot(cx - mcx, cy - mcy) for cx, cy in centers]
        med_dist = median(dists)
        # robust spread: median absolute deviation of distances
        mad = median([abs(d - med_dist) for d in dists])
        # threshold: comfortably beyond the cluster. Floor avoids div-by-zero
        # for perfectly clustered scenes; the 3x factor matches "3x scene/2".
        threshold = max(3.0 * (med_dist + mad), med_dist + 5.0 * (mad + 1.0), 400.0)
        for e, d in zip(live, dists):
            if d > threshold:
                warnings.append(
                    f"stray element '{e.get('id')}' is {d:.0f}px from scene cluster "
                    f"(>{threshold:.0f}px) — check for typo coordinates"
                )

    if warnings:
        for w in warnings:
            print(f"WARN: {w}")
        return 1 if args.strict else 0
    print("OK: no issues")
    return 0


# ===========================================================================
# connect
# ===========================================================================
HEAD_CHOICES = [
    "none", "arrow", "bar", "circle", "triangle", "diamond",
    "crowfoot_one", "crowfoot_many", "crowfoot_one_or_many",
]


def _head_value(v):
    return None if v in (None, "none") else v


def _style_to_stroke(style):
    return {"solid": "solid", "dashed": "dashed", "dotted": "dotted"}.get(style, "solid")


def _unique_arrow_id(scene, from_id, to_id):
    base = f"arrow-{from_id}-{to_id}"
    existing = {e.get("id") for e in elements_of(scene)}
    if base not in existing:
        return base
    n = 2
    while f"{base}-{n}" in existing:
        n += 1
    return f"{base}-{n}"


def _count_existing_arrows_between(scene, a_id, b_id):
    n = 0
    for e in elements_of(scene):
        if e.get("type") != "arrow":
            continue
        sb = (e.get("startBinding") or {}).get("elementId")
        eb = (e.get("endBinding") or {}).get("elementId")
        pair = {sb, eb}
        if pair == {a_id, b_id}:
            n += 1
    return n


def _register_bound(shape, ref_id, ref_type="arrow"):
    be = shape.get("boundElements")
    if not isinstance(be, list):
        be = []
    if not any(isinstance(x, dict) and x.get("id") == ref_id for x in be):
        be.append({"id": ref_id, "type": ref_type})
    shape["boundElements"] = be


def _segments_intersect_bbox(p0, p1, bbox, pad=0.0):
    """True if segment p0->p1 passes through (or touches) bbox (axis-aligned)."""
    minx, miny, maxx, maxy = bbox
    minx -= pad
    miny -= pad
    maxx += pad
    maxy += pad
    x0, y0 = p0
    x1, y1 = p1
    # Liang-Barsky clip
    dx = x1 - x0
    dy = y1 - y0
    p = [-dx, dx, -dy, dy]
    q = [x0 - minx, maxx - x0, y0 - miny, maxy - y0]
    t0, t1 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if abs(pi) < 1e-12:
            if qi < 0:
                return False
        else:
            r = qi / pi
            if pi < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1


def cmd_connect(args):
    path = Path(args.file)
    if not path.exists():
        print(f"Error: file not found: {path}", file=sys.stderr)
        return 1
    scene = load_scene(path)
    from_el = find_element(scene, args.from_id)
    to_el = find_element(scene, args.to_id)
    if from_el is None:
        print(f"Error: fromId '{args.from_id}' not found", file=sys.stderr)
        return 1
    if to_el is None:
        print(f"Error: toId '{args.to_id}' not found", file=sys.stderr)
        return 1

    gap = 6.0
    fc = shape_center(from_el)
    tc = shape_center(to_el)

    elbowed = bool(args.elbow)
    from_side = args.from_side
    to_side = args.to_side

    # For elbow arrows with auto sides, exit/enter along the dominant axis so
    # the orthogonal route is clean (vertical flow -> bottom/top, else left/right).
    if elbowed:
        dx = tc[0] - fc[0]
        dy = tc[1] - fc[1]
        if from_side == "auto":
            if abs(dy) >= abs(dx):
                from_side = "bottom" if dy >= 0 else "top"
            else:
                from_side = "right" if dx >= 0 else "left"
        if to_side == "auto":
            if abs(dy) >= abs(dx):
                to_side = "top" if dy >= 0 else "bottom"
            else:
                to_side = "left" if dx >= 0 else "right"

    start = edge_point(from_el, tc[0], tc[1], from_side, gap)
    end = edge_point(to_el, fc[0], fc[1], to_side, gap)

    arrow_id = _unique_arrow_id(scene, args.from_id, args.to_id)

    # spread focus when arrows already exist between this pair
    existing = _count_existing_arrows_between(scene, args.from_id, args.to_id)
    focus = 0.0
    if existing > 0:
        # alternate +/- in steps of 0.3
        step = (existing + 1) // 2
        sign = -1 if existing % 2 == 0 else 1
        focus = sign * 0.3 * step
        focus = max(-0.9, min(0.9, focus))

    sx, sy = start
    ex, ey = end

    if elbowed:
        # Build orthogonal route. Exit direction is set by the start side:
        #  - vertical exit (top/bottom) -> leave vertically: V-then-H
        #  - horizontal exit (left/right) -> leave horizontally: H-then-V
        # When the two sides are parallel (both vertical / both horizontal),
        # use a 4-point Z route through the midpoint so both ends stay
        # perpendicular to their shapes. Then pick the variant (where a choice
        # remains) whose middle segment avoids both shape bboxes.
        a_bb = elem_bbox(from_el)
        b_bb = elem_bbox(to_el)

        def route(points_abs):
            return [[px - sx, py - sy] for (px, py) in points_abs]

        start_vertical = from_side in ("top", "bottom")
        end_vertical = to_side in ("top", "bottom")

        hv = [(sx, sy), (ex, sy), (ex, ey)]   # leave horizontally
        vh = [(sx, sy), (sx, ey), (ex, ey)]   # leave vertically

        def crosses(route_pts):
            for k in range(len(route_pts) - 1):
                seg = (route_pts[k], route_pts[k + 1])
                # ignore the first/last short stub touching its own shape
                if _segments_intersect_bbox(seg[0], seg[1], a_bb) or \
                   _segments_intersect_bbox(seg[0], seg[1], b_bb):
                    # allow segments that only touch at the bound endpoint
                    pass
                if _segments_intersect_bbox(seg[0], seg[1], a_bb, pad=-1) or \
                   _segments_intersect_bbox(seg[0], seg[1], b_bb, pad=-1):
                    return True
            return False

        if start_vertical and end_vertical:
            # both vertical: Z route with horizontal mid at the y-midpoint
            mid_y = (sy + ey) / 2.0
            chosen = [(sx, sy), (sx, mid_y), (ex, mid_y), (ex, ey)]
        elif (not start_vertical) and (not end_vertical):
            # both horizontal: Z route with vertical mid at the x-midpoint
            mid_x = (sx + ex) / 2.0
            chosen = [(sx, sy), (mid_x, sy), (mid_x, ey), (ex, ey)]
        elif start_vertical:
            chosen = vh
        else:
            chosen = hv
        rel_points = route(chosen)
        # de-dup consecutive identical points
        dedup = [rel_points[0]]
        for p in rel_points[1:]:
            if abs(p[0] - dedup[-1][0]) > 1e-6 or abs(p[1] - dedup[-1][1]) > 1e-6:
                dedup.append(p)
        rel_points = dedup if len(dedup) >= 2 else [[0, 0], [ex - sx, ey - sy]]
    else:
        rel_points = [[0, 0], [ex - sx, ey - sy]]

    arrow = {
        "id": arrow_id,
        "type": "arrow",
        "x": sx,
        "y": sy,
        "width": abs(ex - sx),
        "height": abs(ey - sy),
        "strokeColor": args.color,
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": args.width,
        "strokeStyle": _style_to_stroke(args.style),
        "roughness": 0 if elbowed else 1,
        "opacity": 100,
        "points": rel_points,
        "startBinding": {"elementId": args.from_id, "focus": focus, "gap": gap},
        "endBinding": {"elementId": args.to_id, "focus": focus, "gap": gap},
        "startArrowhead": _head_value(args.start_head),
        "endArrowhead": _head_value(args.end_head),
        "boundElements": [],
    }
    if elbowed:
        arrow["elbowed"] = True
        arrow["roundness"] = None

    # append arrow before label text (z-order: arrows late, text last)
    scene.setdefault("elements", []).append(arrow)

    # register both-direction bindings on the shapes
    _register_bound(from_el, arrow_id, "arrow")
    _register_bound(to_el, arrow_id, "arrow")

    note = None
    if args.label:
        label_id = f"{arrow_id}-label"
        fs = args.label_size
        lines = args.label.split("\n")
        est_w, est_h = text_dims(lines, fs)
        midx = sx + (ex - sx) / 2.0
        midy = sy + (ey - sy) / 2.0
        label = {
            "id": label_id,
            "type": "text",
            "x": midx - est_w / 2.0,
            "y": midy - est_h / 2.0,
            "width": est_w,
            "height": est_h,
            "strokeColor": args.color if args.color != "#1e1e1e" else "#1e1e1e",
            "backgroundColor": "transparent",
            "fillStyle": "solid",
            "strokeWidth": 2,
            "strokeStyle": "solid",
            "roughness": 1,
            "opacity": 100,
            "text": args.label,
            "originalText": args.label,
            "fontSize": fs,
            "fontFamily": 5,
            "textAlign": "center",
            "verticalAlign": "middle",
            "lineHeight": 1.25,
            "containerId": arrow_id,
        }
        scene["elements"].append(label)
        # register label on arrow's boundElements
        be = arrow["boundElements"]
        be.append({"id": label_id, "type": "text"})

    save_scene(path, scene)
    kind = "elbow" if elbowed else "straight"
    msg = (
        f"Connected '{args.from_id}' -> '{args.to_id}' via arrow '{arrow_id}' "
        f"({kind}, focus={focus:.2f})"
    )
    if args.label:
        msg += f" with label '{args.label}'"
    print(msg)
    if note:
        print(note)
    return 0


# ===========================================================================
# textbox
# ===========================================================================
def cmd_textbox(args):
    path = Path(args.file)
    if not path.exists():
        print(f"Error: file not found: {path}", file=sys.stderr)
        return 1
    scene = load_scene(path)
    container = find_element(scene, args.container_id)
    if container is None:
        print(f"Error: containerId '{args.container_id}' not found", file=sys.stderr)
        return 1

    fs = args.size
    font = args.font
    align = args.align
    cw = container.get("width", 0.0)
    ch = container.get("height", 0.0)
    inner_w = cw - 20.0
    line_height = 1.25

    lines = wrap_text(args.text, inner_w, fs)
    est_w, est_h = text_dims(lines, fs, line_height)

    note = None
    # grow container height if text cannot fit vertically (excalidraw behavior)
    needed_h = est_h + 10.0
    if needed_h > ch:
        new_h = math.ceil(needed_h / 20.0) * 20.0  # snap to grid
        container["height"] = new_h
        ch = new_h
        note = (
            f"Note: grew container '{args.container_id}' height to {new_h:.0f} "
            f"to fit text ({len(lines)} lines)"
        )

    # remove any existing bound text for this container
    existing_text_ids = set()
    for be in list(container.get("boundElements") or []):
        if isinstance(be, dict) and be.get("type") == "text":
            existing_text_ids.add(be.get("id"))
    if existing_text_ids:
        scene["elements"] = [
            e
            for e in elements_of(scene)
            if not (e.get("type") == "text" and e.get("id") in existing_text_ids)
        ]
        container["boundElements"] = [
            be
            for be in (container.get("boundElements") or [])
            if not (isinstance(be, dict) and be.get("id") in existing_text_ids)
        ]

    text_id = f"{args.container_id}-text"
    cx = container.get("x", 0.0)
    cy = container.get("y", 0.0)
    if align == "left":
        tx = cx + 10.0
    else:  # center / right anchored from center for our literal renderer
        tx = cx + (cw - est_w) / 2.0
    ty = cy + (ch - len(lines) * fs * line_height) / 2.0

    wrapped_text = "\n".join(lines)
    text_el = {
        "id": text_id,
        "type": "text",
        "x": tx,
        "y": ty,
        "width": est_w,
        "height": est_h,
        "strokeColor": args.color,
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 2,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "text": wrapped_text,
        "originalText": args.text,
        "fontSize": fs,
        "fontFamily": font,
        "textAlign": align,
        "verticalAlign": "middle",
        "lineHeight": line_height,
        "containerId": args.container_id,
    }
    scene.setdefault("elements", []).append(text_el)
    _register_bound(container, text_id, "text")

    save_scene(path, scene)
    print(
        f"Added bound text '{text_id}' to container '{args.container_id}' "
        f"({len(lines)} line(s), {fs}px)"
    )
    if note:
        print(note)
    return 0


# ===========================================================================
# share
# ===========================================================================
CONCAT_BUFFERS_VERSION = 1


def _concat_buffers(*bufs: bytes) -> bytes:
    """Excalidraw concatBuffers: [u32 version=1][u32 len][data]..."""
    out = bytearray()
    out += CONCAT_BUFFERS_VERSION.to_bytes(4, "big")
    for b in bufs:
        out += len(b).to_bytes(4, "big")
        out += b
    return bytes(out)


def _b64url_nopad(raw: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def cmd_share(args):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    path = Path(args.file)
    if not path.exists():
        print(f"Error: file not found: {path}", file=sys.stderr)
        return 1

    # Read raw scene bytes (UTF-8). Re-serialize compactly for transport.
    scene = load_scene(path)
    scene_json = json.dumps(scene, ensure_ascii=False, separators=(",", ":"))
    data_bytes = scene_json.encode("utf-8")

    # 1. inner = concatBuffers(fileMetadata="{}", data)
    file_metadata = b"{}"
    inner = _concat_buffers(file_metadata, data_bytes)

    # 2. zlib deflate (pako@1 == zlib-wrapped deflate)
    compressed = zlib.compress(inner)

    # 3. AES-GCM 128-bit key + 12-byte IV; ciphertext includes 16-byte tag (matches WebCrypto)
    key = os.urandom(16)
    iv = os.urandom(12)
    aes = AESGCM(key)
    ciphertext = aes.encrypt(iv, compressed, None)

    # 4. encodingMeta
    encoding_meta = json.dumps(
        {"version": 2, "compression": "pako@1", "encryption": "AES-GCM"},
        separators=(",", ":"),
    ).encode("utf-8")

    # 5. outer = concatBuffers(encodingMeta, iv, ciphertext)
    payload = _concat_buffers(encoding_meta, iv, ciphertext)

    # 6. POST
    url = "https://json.excalidraw.com/api/v2/post/"
    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/octet-stream"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as ex:
        print(f"Error: upload failed: {ex.code} {ex.reason}", file=sys.stderr)
        return 1
    except urllib.error.URLError as ex:
        print(f"Error: upload failed: {ex.reason}", file=sys.stderr)
        return 1

    try:
        result = json.loads(body)
        file_id = result["id"]
    except (ValueError, KeyError):
        print(f"Error: unexpected response: {body[:200]}", file=sys.stderr)
        return 1

    # 7. key as base64url no-padding (JWK 'k' format) -> URL
    key_b64 = _b64url_nopad(key)
    link = f"https://excalidraw.com/#json={file_id},{key_b64}"
    print(link)
    return 0


# ===========================================================================
# argparse
# ===========================================================================
def build_parser():
    p = argparse.ArgumentParser(
        prog="excal.py",
        description="Helper CLI for the excalidraw skill.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("render", help="render .excalidraw to PNG")
    pr.add_argument("file")
    pr.add_argument("-o", "--output")
    pr.add_argument("--scale", type=float, default=2.0)
    pr.set_defaults(func=cmd_render)

    pc = sub.add_parser("check", help="geometric lint")
    pc.add_argument("file")
    pc.add_argument("--strict", action="store_true", help="exit 1 if warnings")
    pc.set_defaults(func=cmd_check)

    pcon = sub.add_parser("connect", help="author edge-to-edge bound arrow")
    pcon.add_argument("file")
    pcon.add_argument("from_id", metavar="fromId")
    pcon.add_argument("to_id", metavar="toId")
    pcon.add_argument("--label")
    pcon.add_argument("--label-size", type=int, default=16)
    pcon.add_argument(
        "--style", choices=["solid", "dashed", "dotted"], default="solid"
    )
    pcon.add_argument("--color", default="#1e1e1e")
    pcon.add_argument("--width", type=int, default=2)
    pcon.add_argument("--elbow", action="store_true")
    pcon.add_argument("--start-head", choices=HEAD_CHOICES, default="none")
    pcon.add_argument("--end-head", choices=HEAD_CHOICES, default="arrow")
    pcon.add_argument(
        "--from-side",
        dest="from_side",
        choices=["auto", "top", "bottom", "left", "right"],
        default="auto",
    )
    pcon.add_argument(
        "--to-side",
        dest="to_side",
        choices=["auto", "top", "bottom", "left", "right"],
        default="auto",
    )
    pcon.set_defaults(func=cmd_connect)

    pt = sub.add_parser("textbox", help="add centered bound text to a shape")
    pt.add_argument("file")
    pt.add_argument("container_id", metavar="containerId")
    pt.add_argument("text")
    pt.add_argument("--size", type=int, default=16)
    pt.add_argument("--font", type=int, default=5)
    pt.add_argument("--color", default="#1e1e1e")
    pt.add_argument(
        "--align", choices=["left", "center", "right"], default="center"
    )
    pt.set_defaults(func=cmd_textbox)

    ps = sub.add_parser("share", help="upload encrypted, print excalidraw.com link")
    ps.add_argument("file")
    ps.set_defaults(func=cmd_share)

    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
