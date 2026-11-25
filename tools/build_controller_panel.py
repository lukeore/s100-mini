"""Build a JLCPCB-assembly panel of the controller and plate with KiKit."""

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
OUTPUT = ROOT / "panel" / "controller_plate_panel.kicad_pcb"
# KiKit's JLCPCB presets: 1.152 mm assembly tooling holes and V-cuts drawn
# on Edge.Cuts. Both boards are separated by V-score only. They sit in a
# 2 mm routed slot inside 5 mm rails and are held by breakaway tabs that are
# V-scored along the board edge, so rounded corners, the controller notch and
# the overhanging J1 header keep their routed outline and no tab leaves a
# stub or mouse-bite serrations on a board.
PRESET = obtainPreset(
    [":jlcTooling", ":jlcVcuts"],
    framing={
        "type": "frame",
        "width": "5mm",
        "hspace": "2mm",
        "vspace": "2mm",
        "maxtotalwidth": "250mm",
        "maxtotalheight": "250mm",
    },
    tooling={"hoffset": "2.5mm", "voffset": "2.5mm"},
    fiducials={
        "type": "3fid",
        "hoffset": "12mm",
        "voffset": "3.85mm",
        "coppersize": "1mm",
        "opening": "2mm",
    },
    post={"millradius": "1mm", "reconstructarcs": False, "refillzones": True},
)
SLOT = PRESET["framing"]["hspace"]
# JLCPCB: V-cuts at least 2 mm apart (3 mm recommended), so the board-to-board
# gap is 3 mm. Breakaway tabs without mouse bites must be at least 4 mm wide.
BOARD_GAP = fromMm(3)
MIN_TAB_WIDTH = fromMm(4)
MIN_FRAME_BITE = fromMm(1)

PLATE, CTRL = 0, 1
# (board, edge, tab centre in mm from the edge's top/left end, width in mm).
# The controller's bottom edge carries the overhanging J1 header and faces
# open space; its right-edge tabs stay clear of the outline notch.
FRAME_TABS = [
    (PLATE, "top", 20.85, 20),
    (PLATE, "bottom", 20.85, 20),
    (PLATE, "left", 18, 15),
    (PLATE, "left", 55.3, 15),
    (PLATE, "left", 92.6, 15),
    (CTRL, "top", 15, 16),
    (CTRL, "right", 14, 15),
    (CTRL, "right", 42, 15),
]
# Tabs across the gap between the plate's right edge and the controller's
# left edge: (centre in mm below the controller's top edge, width in mm).
BOARD_TABS = [(12, 12), (61, 12)]

DIRECTIONS = {"top": (0, 1), "bottom": (0, -1), "left": (1, 0), "right": (-1, 0)}


def edge_point(bounds, edge, offset):
    minx, miny, maxx, maxy = bounds
    offset = fromMm(offset)
    return {
        "top": (minx + offset, miny),
        "bottom": (minx + offset, maxy),
        "left": (minx, miny + offset),
        "right": (maxx, miny + offset),
    }[edge]


def frame_tab(panel, board_index, edge, offset, width, frame, other_board):
    """Bridge a straight board edge across the routed slot into the rail."""
    if fromMm(width) < MIN_TAB_WIDTH:
        raise RuntimeError(f"Tab on {edge} edge is narrower than 4 mm")
    substrate = panel.substrates[board_index]
    x, y = edge_point(substrate.substrates.bounds, edge, offset)
    dx, dy = DIRECTIONS[edge]
    origin = (x - dx * (SLOT + MIN_FRAME_BITE), y - dy * (SLOT + MIN_FRAME_BITE))
    try:
        tab, cut = substrate.tab(origin, (dx, dy), fromMm(width), maxHeight=SLOT + fromMm(3))
    except TabError as error:
        raise RuntimeError(f"Tab on {edge} edge at {offset} mm misses the board") from error
    if tab.intersection(frame).area < fromMm(width) * MIN_FRAME_BITE * 0.9:
        raise RuntimeError(f"Tab on {edge} edge at {offset} mm does not reach the rail")
    if tab.intersects(other_board):
        raise RuntimeError(f"Tab on {edge} edge at {offset} mm touches the other board")
    if len(cut.simplify(fromMm(0.001)).coords) != 2:
        raise RuntimeError(f"Tab on {edge} edge at {offset} mm is not on a straight edge")
    panel.appendSubstrate(tab)
    return cut


def board_tab(panel, plate, ctrl, offset, width):
    """Join the plate's right edge to the controller's left edge."""
    left, right = plate.bounds[2], ctrl.bounds[0]
    centre = ctrl.bounds[1] + fromMm(offset)
    lo, hi = centre - fromMm(width) / 2, centre + fromMm(width) / 2
    eps = fromMm(0.01)
    tab = box(left - eps, lo, right + eps, hi)
    if tab.difference(plate.union(ctrl)).area < (right - left) * (hi - lo) * 0.99:
        raise RuntimeError(f"Board tab at {offset} mm overlaps a board")
    for board, x in ((plate, left), (ctrl, right)):
        edge = LineString([(x, lo), (x, hi)])
        if board.exterior.intersection(edge.buffer(eps)).length < (hi - lo) * 0.99:
            raise RuntimeError(f"Board tab at {offset} mm is not on a straight edge")
    panel.appendSubstrate(tab)
    return [LineString([(left, hi), (left, lo)]), LineString([(right, lo), (right, hi)])]


def check_tab_contacts(panel, boards, cuts):
    """Ensure each board joins the panel only at its V-scored tabs."""
    eps = fromMm(0.05)
    substrate = panel.boardSubstrate.substrates
    tab_zones = unary_union([cut.buffer(fromMm(0.5)) for cut in cuts])
    for name, board in boards:
        outside = substrate.difference(board.buffer(eps))
        contact = board.exterior.intersection(outside.buffer(2 * eps))
        stray = contact.difference(tab_zones)
        for part in listGeometries(linemerge(stray) if not stray.is_empty else stray):
            # Mill fillets at tab corners touch the board edge only briefly.
            if part.length > fromMm(1.5):
                x, y = part.coords[0]
                raise RuntimeError(
                    f"{name} joins the panel outside a tab near "
                    f"({toMm(x):.1f}, {toMm(y):.1f})"
                )


def main():
    fakeKiCADGui()
    panel = Panel(str(OUTPUT))
    # The plate is rotated to 41.7 x 110.6 mm with its top-left corner at
    # (100, 100); the controller sits BOARD_GAP to its right, tops level.
    ctrl_left = 100 + 41.7 + toMm(BOARD_GAP)
    sources = [
        ("PLATE", ROOT / "plate" / "plate.kicad_pcb", 90, 100 + 41.7 / 2, 100 + 110.6 / 2),
        ("CTRL", ROOT / "controller" / "controller.kicad_pcb", 0,
         ctrl_left + 30.01 / 2, 100 + 70 / 2),
    ]

    first_board = pcbnew.LoadBoard(str(sources[CTRL][1]))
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
            inheritDrc=(name == "CTRL"),
        )

    plate, ctrl = (s.substrates for s in panel.substrates)
    if abs(plate.bounds[1] - ctrl.bounds[1]) > fromMm(0.01):
        raise RuntimeError("The plate and controller top edges must be level")
    if abs(ctrl.bounds[0] - plate.bounds[2] - BOARD_GAP) > fromMm(0.01):
        raise RuntimeError("The board-to-board gap is not 3 mm")
    for footprint in panel.board.GetFootprints():
        footprint.Reference().SetVisible(False)

    framing = PRESET["framing"]
    panel.makeFrame(
        framing["width"], framing["width"], framing["hspace"], framing["vspace"],
        framing["mintotalwidth"], framing["mintotalheight"],
        framing["maxtotalwidth"], framing["maxtotalheight"],
    )
    boards = plate.union(ctrl)
    frame = panel.boardSubstrate.substrates.difference(boards)

    others = {PLATE: ctrl, CTRL: plate}
    cuts = [
        frame_tab(panel, board, edge, offset, width, frame, others[board])
        for board, edge, offset, width in FRAME_TABS
    ]
    for offset, width in BOARD_TABS:
        cuts.extend(board_tab(panel, plate, ctrl, offset, width))

    substrate = panel.boardSubstrate.substrates
    if substrate.geom_type != "Polygon" or not substrate.is_valid:
        raise RuntimeError("The panel substrate is not a single valid outline")

    buildTooling(PRESET, panel)
    buildFiducials(PRESET, panel)
    buildPostprocessing(PRESET["post"], panel)
    check_tab_contacts(panel, [("Plate", plate), ("Controller", ctrl)], cuts)
    makeTabCuts(PRESET, panel, cuts)

    vcuts = sorted(panel.vVCuts), sorted(panel.hVCuts)
    for positions in vcuts:
        for a, b in zip(positions, positions[1:]):
            if b - a < BOARD_GAP - fromMm(0.01):
                raise RuntimeError("Two V-cuts are closer than 3 mm")
    if panel.hasErrors():
        details = "\n".join(
            f"({toMm(position.x):.2f}, {toMm(position.y):.2f}): {message}"
            for position, message in panel.errors
        )
        raise RuntimeError(f"KiKit reported panel errors:\n{details}")

    panel.save(reconstructArcs=False, refillAllZones=True)
    minx, miny, maxx, maxy = panel.panelBBox()
    print(
        f"Created {OUTPUT}\n"
        f"Panel size: {toMm(maxx - minx):.2f} x {toMm(maxy - miny):.2f} mm, "
        f"{len(FRAME_TABS) + len(BOARD_TABS)} V-scored tabs, "
        f"V-cuts x={[round(toMm(v), 2) for v in vcuts[0]]} "
        f"y={[round(toMm(v), 2) for v in vcuts[1]]}"
    )


if __name__ == "__main__":
    main()
