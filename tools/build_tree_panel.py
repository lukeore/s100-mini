"""Build a JLCPCB-ready two-tree panel with KiKit's Python API."""

from pathlib import Path

import pcbnew
from shapely.geometry import LineString, box
from shapely.ops import linemerge, unary_union

from kikit.common import fakeKiCADGui, fromDegrees, fromMm, toMm
from kikit.panelize import Origin, Panel
from kikit.panelize_ui_impl import (
    buildFiducials, buildPostprocessing, buildTooling,
    makeTabCuts, obtainPreset,
)
from kikit.substrate import TabError, listGeometries


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tree" / "tree_panel.kicad_pcb"
# KiKit's JLCPCB preset, aligned with JLCPCB's published mouse-bite panel
# rules: 2 mm board spacing, 5 mm tooling edges, 5 mm minimum tab width,
# 0.5 mm bites with a 0.25 mm gap, 2 mm tooling holes and 1 mm fiducials
# centred 3.85 mm from the panel edge.
PRESET = obtainPreset(
    [":jlcTooling"],
    framing={
        "type": "tightframe",
        "width": "5mm",
        "slotwidth": "2mm",
        "hspace": "2mm",
        "vspace": "2mm",
        "maxtotalwidth": "250mm",
        "maxtotalheight": "250mm",
    },
    cuts={
        "type": "mousebites",
        "drill": "0.5mm",
        "spacing": "0.75mm",
        "offset": "0.25mm",
        "prolong": "0.5mm",
    },
    tooling={"size": "2mm", "hoffset": "2.5mm", "voffset": "2.5mm"},
    fiducials={
        "type": "3fid",
        "hoffset": "12mm",
        "voffset": "3.85mm",
        "coppersize": "1mm",
        "opening": "2mm",
    },
    # Arc reconstruction is off: reconstructed fillet arcs make refilled zones
    # land a few microns inside the 0.5 mm copper-to-edge rule.
    post={"millradius": "1mm", "reconstructarcs": False, "refillzones": True},
)
SLOT = PRESET["framing"]["slotwidth"]
TAB_WIDTH = fromMm(5)
MIN_FRAME_BITE = fromMm(1)
# Frame strips narrower than JLCPCB's 3 mm minimum tooling edge are milled away.
MIN_FRAME_WIDTH = fromMm(3)
# Tree B is nested 1 mm higher than build_panel.py places it. This keeps the
# 2 mm slot between the trees but grows the facing tier-underside overlap in
# the centre from ~5.0 mm to ~6.0 mm, enough for full 5 mm+ bridge tabs.
TREE_B_Y = 108.9379

# (board, edge x, tab centre y, direction into the board). All tabs sit on
# unseen edges: tree bases (rear) and the undersides of the branch tiers.
# Tabs are centred on their edges so the 2 mm router can clear both sides.
# The 7 mm undersides of the lowest branches are too short for a 5 mm tab
# plus router clearance, so they are left free.
FRAME_TABS = [
    # Tree A: base rear, between legs and slot, then the tier undersides.
    (0, 10.225, 32.3, 1),
    (0, 10.225, 51.7, 1),
    (0, 10.225, 62.3, 1),
    (0, 10.225, 81.7, 1),
    (0, 60.225, 29.6, 1),
    (0, 92.225, 36.6, 1),
    # Tree B: base rear clear of the J1 header, then the tier undersides.
    (1, 140.225, 85, -1),
    (1, 140.225, 96, -1),
    (1, 140.225, 107, -1),
    (1, 90.225, 136.3, -1),
    (1, 58.225, 129.3, -1),
]

# Board-to-board bridges across the 2 mm slot in the centre of the panel:
# (tree A underside x, tree B underside x, approximate centre y). Each spans
# the full overlap of the facing tier undersides (tip corner to tip corner);
# both ends open into the diagonal slots, so the router clears them.
BRIDGE_TABS = [
    (92.225, 90.225, 79.0),
    (60.225, 58.225, 87.0),
]


def frame_tab(panel, board_index, x, y, direction, frame, other_board):
    """Bridge a straight board edge across the milled slot into the frame."""
    origin = (fromMm(x) - direction * (SLOT + MIN_FRAME_BITE), fromMm(y))
    try:
        bridge, cut = panel.substrates[board_index].tab(
            origin, (direction, 0), TAB_WIDTH, maxHeight=SLOT + fromMm(3)
        )
    except TabError as error:
        raise RuntimeError(f"Tab at ({x}, {y}) does not meet its board edge") from error
    if bridge.intersection(frame).area < TAB_WIDTH * MIN_FRAME_BITE * 0.9:
        raise RuntimeError(f"Tab at ({x}, {y}) does not reach frame material")
    if bridge.intersects(other_board):
        raise RuntimeError(f"Tab at ({x}, {y}) touches the other tree")
    panel.appendSubstrate(bridge)
    return cut


def edge_span(tree, x, near_y):
    """Return the y extent of the straight vertical tree edge at x near near_y."""
    strip = box(fromMm(x) - fromMm(0.01), 0, fromMm(x) + fromMm(0.01), fromMm(1000))
    spans = [
        (part.bounds[1], part.bounds[3])
        for part in listGeometries(linemerge(tree.exterior.intersection(strip)))
        if part.bounds[1] <= fromMm(near_y) <= part.bounds[3]
    ]
    if len(spans) != 1:
        raise RuntimeError(f"No straight edge at x={x} near y={near_y}")
    return spans[0]


def bridge_tab(panel, a, b, ax, bx, near_y):
    """Join the facing tier undersides of both trees with a mouse-bite bridge."""
    a_lo, a_hi = edge_span(a, ax, near_y)
    b_lo, b_hi = edge_span(b, bx, near_y)
    lo, hi = max(a_lo, b_lo), min(a_hi, b_hi)
    if hi - lo < TAB_WIDTH:
        raise RuntimeError(f"Bridge near y={near_y} is only {toMm(hi - lo):.2f} mm wide")
    eps = fromMm(0.01)
    bridge = box(fromMm(bx) - eps, lo, fromMm(ax) + eps, hi)
    if bridge.difference(a.union(b)).area < (fromMm(ax) - fromMm(bx)) * (hi - lo) * 0.99:
        raise RuntimeError(f"Bridge near y={near_y} overlaps a tree")
    panel.appendSubstrate(bridge)
    # Orientation matches KiKit's own tab cuts so the bites offset into each tree.
    return [
        LineString([(fromMm(ax), hi), (fromMm(ax), lo)]),
        LineString([(fromMm(bx), lo), (fromMm(bx), hi)]),
    ]


def remove_thin_frame(panel, boards):
    """Mill away frame strips narrower than MIN_FRAME_WIDTH and loose islands."""
    frame = panel.boardSubstrate.substrates.difference(boards)
    radius = MIN_FRAME_WIDTH / 2
    opened = frame.buffer(-radius, join_style="mitre").buffer(
        radius, join_style="mitre"
    ).intersection(frame)
    frame = max(listGeometries(opened), key=lambda part: part.area)
    panel.boardSubstrate.substrates = unary_union([boards, frame])
    panel.boardSubstrate.oriented = False
    return frame


def check_tab_contacts(panel, trees, cuts):
    """Ensure each tree joins the panel only through its mouse-bite tabs."""
    eps = fromMm(0.05)
    substrate = panel.boardSubstrate.substrates
    tab_zones = unary_union([cut.buffer(fromMm(0.5)) for cut in cuts])
    for name, tree in trees:
        outside = substrate.difference(tree.buffer(eps))
        contact = tree.exterior.intersection(outside.buffer(2 * eps))
        stray = contact.difference(tab_zones)
        for part in listGeometries(linemerge(stray) if not stray.is_empty else stray):
            # Mill fillets in the tree's own inner corners touch ~2 mm of edge.
            if part.length > fromMm(3):
                x, y = part.coords[0]
                raise RuntimeError(
                    f"{name} joins the panel without mouse bites near "
                    f"({toMm(x):.1f}, {toMm(y):.1f})"
                )


def main():
    fakeKiCADGui()
    panel = Panel(str(OUTPUT))
    sources = [
        ("TREEA", ROOT / "tree" / "tree_a.kicad_pcb", 270, 77.11245, 56.99265),
        ("TREEB", ROOT / "tree" / "tree_b.kicad_pcb", 90, 88.2249, TREE_B_Y),
    ]

    first_board = pcbnew.LoadBoard(str(sources[0][1]))
    panel.inheritDesignSettings(first_board)
    panel.inheritProperties(first_board)
    panel.inheritTitleBlock(first_board)
    panel.inheritLayerNames(first_board)
    for name, source, angle, x, y in sources:
        panel.appendBoard(
            str(source),
            pcbnew.VECTOR2I(fromMm(x), fromMm(y)),
            origin=Origin.Center,
            rotationAngle=fromDegrees(angle),
            tolerance=fromMm(6),
            refRenamer=lambda _index, ref, prefix=name: f"{prefix}_{ref}",
            inheritDrc=(name == "TREEA"),
        )

    a, b = (s.substrates for s in panel.substrates)
    boards = a.union(b)
    if a.distance(b) < SLOT:
        raise RuntimeError("The tree outlines are less than 2 mm apart")
    for footprint in panel.board.GetFootprints():
        footprint.Reference().SetVisible(False)

    # KiKit's buildFraming() removes islands before tabs exist, which would
    # discard both trees, so the preset's tight frame is built directly.
    framing = PRESET["framing"]
    panel.makeTightFrame(
        framing["width"], framing["width"], framing["slotwidth"],
        framing["hspace"], framing["vspace"],
        framing["mintotalwidth"], framing["mintotalheight"],
        framing["maxtotalwidth"], framing["maxtotalheight"],
    )
    frame = remove_thin_frame(panel, boards)

    cuts = [
        frame_tab(panel, i, x, y, d, frame, b if i == 0 else a)
        for i, x, y, d in FRAME_TABS
    ]
    for ax, bx, y in BRIDGE_TABS:
        cuts.extend(bridge_tab(panel, a, b, ax, bx, y))

    substrate = panel.boardSubstrate.substrates
    if substrate.geom_type != "Polygon" or not substrate.is_valid:
        raise RuntimeError("The panel substrate is not a single valid outline")

    buildTooling(PRESET, panel)
    buildFiducials(PRESET, panel)
    buildPostprocessing(PRESET["post"], panel)
    check_tab_contacts(panel, [("Tree A", a), ("Tree B", b)], cuts)
    makeTabCuts(PRESET, panel, cuts)

    if panel.hasErrors():
        details = "\n".join(
            f"({toMm(position.x):.2f}, {toMm(position.y):.2f}): {message}"
            for position, message in panel.errors
        )
        raise RuntimeError(f"KiKit reported panel errors:\n{details}")

    panel.save(reconstructArcs=False, refillAllZones=True)
    rules_path = Path(panel.getDruFilepath())
    rules = rules_path.read_text(encoding="utf-8")
    rules_path.write_text(
        rules.replace("memberOfFootprint('JP1')", "memberOfFootprint('TREEA_JP1')"),
        encoding="utf-8",
    )
    minx, miny, maxx, maxy = panel.panelBBox()
    print(
        f"Created {OUTPUT}\n"
        f"Panel size: {toMm(maxx - minx):.2f} x {toMm(maxy - miny):.2f} mm, "
        f"{len(FRAME_TABS)} frame tabs, {len(BRIDGE_TABS)} centre bridges"
    )


if __name__ == "__main__":
    main()
